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
