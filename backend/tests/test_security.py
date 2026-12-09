from app.security import rate_limiter
from tests.conftest import login_as


def test_health_and_unauthenticated_guard(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["simulation_mode"] is True

    for path in ("/api/locations", "/api/depots", "/api/dispatches", "/api/audit"):
        res = client.get(path)
        assert res.status_code == 401


def test_login_logout_session_and_csrf_protection(client):
    # Bad password fails and is audited
    bad = client.post("/api/auth/login", json={"username": "commander", "password": "WrongPassword!"})
    assert bad.status_code == 401

    csrf = login_as(client, "commander", "ResqCommander!2026")
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "commander"

    # Mutating request without CSRF header must fail with 403
    no_csrf = client.post(
        "/api/simulation/run",
        json={"scenario_name": "Test CSRF", "weather_severity_multiplier": 1.0, "max_dispatches": 3},
    )
    assert no_csrf.status_code == 403
    assert "CSRF" in no_csrf.json()["detail"]

    # Wrong CSRF header must fail with 403
    bad_csrf = client.post(
        "/api/simulation/run",
        headers={"X-CSRF-Token": "forged-token"},
        json={"scenario_name": "Test CSRF", "weather_severity_multiplier": 1.0, "max_dispatches": 3},
    )
    assert bad_csrf.status_code == 403

    # Logout revokes session
    out = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert out.status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_rbac_enforcement_across_roles(client):
    # 1. Observer cannot mutate inventory, run simulation, or approve dispatch
    obs_csrf = login_as(client, "observer", "ResqObserver!2026")
    depots = client.get("/api/depots").json()
    item_id = depots[0]["inventory_items"][0]["id"]
    dispatches = client.get("/api/dispatches").json()
    pending = next(d for d in dispatches if d["status"] == "PENDING_APPROVAL")

    res_inv = client.patch(
        f"/api/inventory/{item_id}",
        headers={"X-CSRF-Token": obs_csrf},
        json={"delta": 100, "reason": "Unauthorized observer restock"},
    )
    assert res_inv.status_code == 403

    res_sim = client.post(
        "/api/simulation/run",
        headers={"X-CSRF-Token": obs_csrf},
        json={"scenario_name": "Observer Attempt", "weather_severity_multiplier": 1.0, "max_dispatches": 3},
    )
    assert res_sim.status_code == 403

    # 2. Operator CAN run simulation & adjust inventory, CANNOT approve dispatch
    op_csrf = login_as(client, "operator", "ResqOperator!2026")
    res_op_sim = client.post(
        "/api/simulation/run",
        headers={"X-CSRF-Token": op_csrf},
        json={"scenario_name": "Operator Run", "weather_severity_multiplier": 1.1, "max_dispatches": 4},
    )
    assert res_op_sim.status_code == 200

    dispatches = client.get("/api/dispatches").json()
    pending = next(d for d in dispatches if d["status"] == "PENDING_APPROVAL")

    res_op_approve = client.post(
        f"/api/dispatches/{pending['id']}/approve",
        headers={"X-CSRF-Token": op_csrf},
        json={"decision": "APPROVE", "notes": "Operator trying to self-approve"},
    )
    assert res_op_approve.status_code == 403

    # Verify DENIED audit entries exist
    audits = client.get("/api/audit?status=DENIED").json()
    assert len(audits) >= 3
    assert any(a["action"] == "AUTHORIZATION_DENIED" for a in audits)


def test_strict_validation_and_login_rate_limiting(client):
    csrf = login_as(client, "commander", "ResqCommander!2026")

    # Extra unknown field rejected by Pydantic extra="forbid"
    extra_field = client.post(
        "/api/simulation/run",
        headers={"X-CSRF-Token": csrf},
        json={
            "scenario_name": "Invalid Extra",
            "weather_severity_multiplier": 1.0,
            "max_dispatches": 3,
            "unexpected_admin_flag": True,
        },
    )
    assert extra_field.status_code == 422

    # Invalid coordinates rejected
    bad_coords = client.post(
        "/api/locations",
        headers={"X-CSRF-Token": csrf},
        json={
            "code": "LOC-BAD1",
            "name": "Bad Coordinate Zone",
            "district": "Test",
            "latitude": 195.0,
            "longitude": 79.5,
            "population_total": 1000,
            "population_affected": 500,
            "vulnerable_count": 100,
            "medical_urgency_index": 0.5,
            "infrastructure_damage_index": 0.5,
            "shelter_deficit_ratio": 0.5,
            "hours_since_resupply": 10,
            "wind_kph": 30,
            "rainfall_mm_hr": 10,
            "flood_depth_m": 0.5,
            "visibility_km": 4,
            "demand_water_liters": 500,
            "demand_food_rations": 200,
            "demand_medical_kits": 10,
            "demand_shelter_kits": 10,
            "demand_fuel_liters": 50,
            "access_mode": "ROAD",
        },
    )
    assert bad_coords.status_code == 422

    # Rate limit login bursts
    rate_limiter.reset()
    statuses = []
    for _ in range(17):
        r = client.post("/api/auth/login", json={"username": "commander", "password": "WrongPassword!"})
        statuses.append(r.status_code)
    assert 429 in statuses


def test_cookie_samesite_configuration_and_validation(client, monkeypatch):
    import pytest
    from fastapi.testclient import TestClient
    from app import config

    # 1. Default development settings -> SameSite=lax, Secure=False
    dev_settings = config.Settings(_env_file=None)
    assert dev_settings.resq_cookie_samesite == "lax"
    assert dev_settings.resq_cookie_secure is False
    dev_settings.validate_runtime_security()

    login_dev = client.post(
        "/api/auth/login",
        json={"username": "commander", "password": "ResqCommander!2026"},
    )
    assert login_dev.status_code == 200
    dev_cookie = login_dev.headers.get("set-cookie", "")
    assert "samesite=lax" in dev_cookie.lower()
    assert "httponly" in dev_cookie.lower()
    assert "; secure" not in dev_cookie.lower()

    csrf_dev = login_dev.json()["csrf_token"]
    logout_dev = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_dev})
    assert logout_dev.status_code == 200
    assert "samesite=lax" in logout_dev.headers.get("set-cookie", "").lower()

    # 2. SameSite=none with Secure=false must be rejected at startup
    with pytest.raises(RuntimeError, match="RESQ_COOKIE_SECURE"):
        config.Settings(
            _env_file=None,
            resq_env="production",
            resq_secret_key="prod-unique-secret-key-at-least-32-chars",
            resq_cookie_samesite="none",
            resq_cookie_secure=False,
        ).validate_runtime_security()

    # 3. SameSite=none with Secure=true passes validation & sets/clears Secure+SameSite=none cookies over HTTPS
    monkeypatch.setenv("RESQ_COOKIE_SAMESITE", "none")
    monkeypatch.setenv("RESQ_COOKIE_SECURE", "true")
    config.get_settings.cache_clear()
    try:
        prod_settings = config.get_settings()
        assert prod_settings.resq_cookie_samesite == "none"
        assert prod_settings.resq_cookie_secure is True
        prod_settings.validate_runtime_security()

        rate_limiter.reset()
        with TestClient(client.app, base_url="https://testserver") as https_client:
            login_prod = https_client.post(
                "/api/auth/login",
                json={"username": "commander", "password": "ResqCommander!2026"},
            )
            assert login_prod.status_code == 200
            prod_cookie = login_prod.headers.get("set-cookie", "").lower()
            assert "samesite=none" in prod_cookie
            assert "secure" in prod_cookie
            assert "httponly" in prod_cookie

            csrf_prod = login_prod.json()["csrf_token"]
            logout_prod = https_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_prod})
            assert logout_prod.status_code == 200
            del_cookie = logout_prod.headers.get("set-cookie", "").lower()
            assert "samesite=none" in del_cookie
            assert "secure" in del_cookie
    finally:
        monkeypatch.delenv("RESQ_COOKIE_SAMESITE", raising=False)
        monkeypatch.delenv("RESQ_COOKIE_SECURE", raising=False)
        config.get_settings.cache_clear()


def test_cors_vercel_origin_and_wildcard_rejection(monkeypatch):
    import pytest
    from fastapi.testclient import TestClient
    from app import config
    from app.main import create_app

    with pytest.raises(RuntimeError, match="Wildcard"):
        config.Settings(_env_file=None, resq_allowed_origins="*").validate_runtime_security()

    vercel_origin = "https://frontend-nu-one-acqc2c386u.vercel.app"
    assert vercel_origin in config.Settings(_env_file=None).allowed_origins_list

    monkeypatch.setenv("RESQ_ALLOWED_ORIGINS", f"http://localhost:3000,{vercel_origin}")
    config.get_settings.cache_clear()
    try:
        with TestClient(create_app()) as cors_client:
            preflight = cors_client.options(
                "/api/auth/login",
                headers={
                    "Origin": vercel_origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type,X-CSRF-Token",
                },
            )
            assert preflight.status_code == 200
            assert preflight.headers.get("access-control-allow-origin") == vercel_origin
            assert preflight.headers.get("access-control-allow-credentials") == "true"

            untrusted = cors_client.options(
                "/api/auth/login",
                headers={
                    "Origin": "https://evil.example.com",
                    "Access-Control-Request-Method": "POST",
                },
            )
            assert untrusted.headers.get("access-control-allow-origin") is None
    finally:
        monkeypatch.delenv("RESQ_ALLOWED_ORIGINS", raising=False)
        config.get_settings.cache_clear()


def test_sqlite_directory_safety_and_postgresql_compatibility(tmp_path):
    import pytest
    from sqlalchemy import Integer, String, text
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable
    from app import config
    from app.database import Base, build_engine, normalize_database_url
    from app.main import ensure_postgresql_schema, migrate_sqlite_schema

    # 1. File-based SQLite creates missing parent directories & enforces PRAGMA foreign_keys
    nested_db = tmp_path / "persistent" / "nested" / "resq_test.db"
    assert not nested_db.parent.exists()
    sqlite_eng = build_engine(f"sqlite:///{nested_db}")
    assert nested_db.parent.exists()
    assert sqlite_eng.get_execution_options().get("schema_translate_map") is None
    with sqlite_eng.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1
    ensure_postgresql_schema(sqlite_eng, "resq_ai")
    sqlite_eng.dispose()

    # 2. In-memory SQLite creates no directories on disk
    mem_eng = build_engine("sqlite:///:memory:")
    assert mem_eng.dialect.name == "sqlite"
    mem_eng.dispose()

    # 3. Schema identifier validation rejects unsafe names
    with pytest.raises(ValueError, match="RESQ_DB_SCHEMA"):
        config.Settings(_env_file=None, resq_db_schema="resq_ai; DROP TABLE users")

    # 4. PostgreSQL URL normalization, pooling config, schema isolation, migration skip & DDL compilation
    assert (
        normalize_database_url("postgres://user:pass@ep-demo.neon.tech/neondb?sslmode=require")
        == "postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require"
    )
    pg_eng = build_engine("postgres://user:pass@localhost:5432/neondb?sslmode=require")
    try:
        assert pg_eng.dialect.name == "postgresql"
        assert pg_eng.pool._pre_ping is True
        assert pg_eng.pool._recycle == 300
        assert pg_eng.pool.size() == 5
        assert pg_eng.pool._max_overflow == 10
        assert pg_eng.get_execution_options().get("schema_translate_map") == {None: "resq_ai"}
        # Must not attempt SQLite PRAGMA/sqlite_master queries on PostgreSQL engines
        migrate_sqlite_schema(pg_eng)
    finally:
        pg_eng.dispose()

    # 5. Verify all ORM foreign keys match their referenced PK types and compile clean PostgreSQL DDL in creation order
    pg_dialect = postgresql.dialect()
    created_order = []
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=pg_dialect))
        assert f"CREATE TABLE {table.name}" in ddl
        assert "AUTOINCREMENT" not in ddl.upper()
        for fk in table.foreign_keys:
            assert fk.column.table.name in created_order, (
                f"{table.name} created before referenced {fk.column.table.name}"
            )
            assert isinstance(fk.parent.type, Integer)
            assert isinstance(fk.column.type, Integer)
            assert type(fk.parent.type) is type(fk.column.type)
            assert fk.parent.type.compile(dialect=pg_dialect) == "INTEGER"
            assert fk.column.type.compile(dialect=pg_dialect) == "INTEGER"
        created_order.append(table.name)

    # Verify schema-translated DDL targets resq_ai.<table_name> for user_sessions -> users
    us_ddl = pg_dialect.ddl_compiler(
        pg_dialect,
        CreateTable(Base.metadata.tables["user_sessions"]),
        schema_translate_map={None: "resq_ai"},
    ).string
    assert "CREATE TABLE __[SCHEMA__none].user_sessions" in us_ddl
    assert "REFERENCES __[SCHEMA__none].users (id)" in us_ddl

    # 6. Verify ensure_postgresql_schema issues CREATE SCHEMA and rejects incompatible public.users.id cleanly
    from unittest.mock import MagicMock
    import app.main as main_mod

    executed_sql = []
    mock_conn = MagicMock()
    mock_conn.execute.side_effect = lambda stmt: executed_sql.append(str(stmt))
    mock_pg = MagicMock()
    mock_pg.dialect.name = "postgresql"
    mock_pg.begin.return_value.__enter__.return_value = mock_conn
    mock_pg.begin.return_value.__exit__.return_value = False

    orig_inspect = main_mod.inspect
    try:
        fake_inspector = MagicMock()
        fake_inspector.has_table.return_value = False
        main_mod.inspect = lambda _conn: fake_inspector
        ensure_postgresql_schema(mock_pg, "resq_ai")
        assert any('CREATE SCHEMA IF NOT EXISTS "resq_ai"' in s for s in executed_sql)

        fake_inspector.has_table.return_value = True
        fake_inspector.get_columns.return_value = [{"name": "id", "type": String(36)}]
        with pytest.raises(RuntimeError, match="incompatible type"):
            ensure_postgresql_schema(mock_pg, "public")
    finally:
        main_mod.inspect = orig_inspect
