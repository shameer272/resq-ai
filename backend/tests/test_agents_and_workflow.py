from tests.conftest import login_as


def test_deterministic_orchestration_and_routing(client):
    csrf = login_as(client, "commander", "ResqCommander!2026")

    run1 = client.post(
        "/api/simulation/run",
        headers={"X-CSRF-Token": csrf},
        json={
            "scenario_name": "Deterministic Check 1",
            "weather_severity_multiplier": 1.0,
            "max_dispatches": 5,
            "replace_pending_proposals": True,
        },
    )
    assert run1.status_code == 200
    data1 = run1.json()
    assert data1["is_simulated"] is True
    assert data1["locations_evaluated"] >= 6
    assert data1["dispatches_proposed"] >= 4
    assert len(data1["trace"]["agents"]) == 4
    supply_step = next(a for a in data1["trace"]["agents"] if a["agent"] == "SupplyAgent")
    assert "required_supplies" in supply_step["output"]
    assert "available_supplies" in supply_step["output"]
    assert "remaining_shortages_after_wave" in supply_step["output"]

    locs1 = {l["code"]: l["severity_score"] for l in client.get("/api/locations").json()}

    run2 = client.post(
        "/api/simulation/run",
        headers={"X-CSRF-Token": csrf},
        json={
            "scenario_name": "Deterministic Check 2",
            "weather_severity_multiplier": 1.0,
            "max_dispatches": 5,
            "replace_pending_proposals": True,
        },
    )
    assert run2.status_code == 200
    locs2 = {l["code"]: l["severity_score"] for l in client.get("/api/locations").json()}
    assert locs1 == locs2

    # Verify blocked corridors, isolated AIR_OR_BOAT ward (HELICOPTER), and 4X4_ONLY ward (CONVOY_4X4)
    weather_step = next(a for a in data1["trace"]["agents"] if a["agent"] == "WeatherAgent")
    assert set(weather_step["output"]["blocked_corridors"]) >= {"COR-BRIDGE-01", "COR-RIV-ISL"}
    assert supply_step["output"]["remaining_shortages_after_wave"]["water_liters"] > 0

    dispatches = client.get("/api/dispatches").json()
    delta_proposals = [d for d in dispatches if d["location_code"] == "LOC-DELTA" and d["status"] == "PENDING_APPROVAL"]
    assert len(delta_proposals) == 1
    assert delta_proposals[0]["vehicle_type"] == "HELICOPTER"
    assert delta_proposals[0]["safety_status"] in ("PASS", "CAUTION")

    coast_proposals = [d for d in dispatches if d["location_code"] == "LOC-COAST" and d["status"] == "PENDING_APPROVAL"]
    assert len(coast_proposals) == 1
    assert coast_proposals[0]["vehicle_type"] in ("CONVOY_4X4", "HELICOPTER")
    assert "COR-BRIDGE-01" not in coast_proposals[0]["corridor_codes"]


def test_dispatch_approval_inventory_reservation_and_delivery_lifecycle(client):
    cmd_csrf = login_as(client, "commander", "ResqCommander!2026")

    dispatches = client.get("/api/dispatches").json()
    target = next(d for d in dispatches if d["status"] == "PENDING_APPROVAL")
    depot_id = target["depot_id"]
    loc_code = target["location_code"]

    # Record pre-approval depot stock and location severity
    depots_before = {d["id"]: d for d in client.get("/api/depots").json()}
    inv_before = {i["resource_type"]: i for i in depots_before[depot_id]["inventory_items"]}
    loc_before = next(l for l in client.get("/api/locations").json() if l["code"] == loc_code)

    # Approve as commander
    approve_res = client.post(
        f"/api/dispatches/{target['id']}/approve",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"decision": "APPROVE", "notes": "Commander approved priority convoy"},
    )
    assert approve_res.status_code == 200
    approved = approve_res.json()
    assert approved["status"] == "APPROVED"
    assert approved["approved_by_username"] == "commander"

    # Inventory must move from available -> reserved atomically
    depots_after_approve = {d["id"]: d for d in client.get("/api/depots").json()}
    inv_after_approve = {i["resource_type"]: i for i in depots_after_approve[depot_id]["inventory_items"]}
    for item in approved["items"]:
        rt = item["resource_type"]
        qty = item["quantity"]
        assert inv_after_approve[rt]["quantity_available"] == inv_before[rt]["quantity_available"] - qty
        assert inv_after_approve[rt]["quantity_reserved"] == inv_before[rt]["quantity_reserved"] + qty

    # Cannot skip directly from APPROVED to DELIVERED without IN_TRANSIT
    invalid_jump = client.post(
        f"/api/dispatches/{target['id']}/status",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"status": "DELIVERED", "checkpoint": "Skip Test", "notes": "Should fail"},
    )
    assert invalid_jump.status_code == 400

    # Operator transitions APPROVED -> IN_TRANSIT -> DELIVERED
    op_csrf = login_as(client, "operator", "ResqOperator!2026")
    transit = client.post(
        f"/api/dispatches/{target['id']}/status",
        headers={"X-CSRF-Token": op_csrf},
        json={"status": "IN_TRANSIT", "checkpoint": "Forward Staging Gate", "notes": "Departed safely"},
    )
    assert transit.status_code == 200
    assert transit.json()["status"] == "IN_TRANSIT"

    delivered = client.post(
        f"/api/dispatches/{target['id']}/status",
        headers={"X-CSRF-Token": op_csrf},
        json={"status": "DELIVERED", "checkpoint": f"{loc_code} Relief Drop", "notes": "Payload handed over"},
    )
    assert delivered.status_code == 200
    deliv_data = delivered.json()
    assert deliv_data["status"] == "DELIVERED"
    assert len(deliv_data["events"]) == 3

    # Reserved inventory released, location unmet demand reduced, severity score drops
    depots_final = {d["id"]: d for d in client.get("/api/depots").json()}
    inv_final = {i["resource_type"]: i for i in depots_final[depot_id]["inventory_items"]}
    for item in approved["items"]:
        rt = item["resource_type"]
        assert inv_final[rt]["quantity_reserved"] == inv_before[rt]["quantity_reserved"]

    loc_after = next(l for l in client.get("/api/locations").json() if l["code"] == loc_code)
    assert loc_after["hours_since_resupply"] == 0.0
    assert loc_after["severity_score"] < loc_before["severity_score"]


def test_dispatch_rejection_and_cancel_releases_stock(client):
    cmd_csrf = login_as(client, "commander", "ResqCommander!2026")
    dispatches = client.get("/api/dispatches").json()
    pending = [d for d in dispatches if d["status"] == "PENDING_APPROVAL"]
    assert len(pending) >= 2

    # Reject first pending dispatch
    rej = client.post(
        f"/api/dispatches/{pending[0]['id']}/approve",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"decision": "REJECT", "notes": "Holding payload for secondary surge"},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    # Approve second and then cancel to verify reserved stock returns to available
    d2 = pending[1]
    depots_pre = {d["id"]: d for d in client.get("/api/depots").json()}
    inv_pre = {i["resource_type"]: i["quantity_available"] for i in depots_pre[d2["depot_id"]]["inventory_items"]}

    app_res = client.post(
        f"/api/dispatches/{d2['id']}/approve",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"decision": "APPROVE", "notes": "Approved temporarily"},
    )
    assert app_res.status_code == 200

    can_res = client.post(
        f"/api/dispatches/{d2['id']}/status",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"status": "CANCELLED", "checkpoint": "Depot Staging", "notes": "Weather hold cancellation"},
    )
    assert can_res.status_code == 200
    assert can_res.json()["status"] == "CANCELLED"

    depots_post = {d["id"]: d for d in client.get("/api/depots").json()}
    inv_post = {i["resource_type"]: i["quantity_available"] for i in depots_post[d2["depot_id"]]["inventory_items"]}
    assert inv_post == inv_pre


def test_demo_reset_rbac_and_audit(client):
    op_csrf = login_as(client, "operator", "ResqOperator!2026")
    denied = client.post("/api/simulation/reset-demo", headers={"X-CSRF-Token": op_csrf})
    assert denied.status_code == 403

    cmd_csrf = login_as(client, "commander", "ResqCommander!2026")
    reset_res = client.post("/api/simulation/reset-demo", headers={"X-CSRF-Token": cmd_csrf})
    assert reset_res.status_code == 200
    assert reset_res.json()["locations_evaluated"] == 6
    audits = client.get("/api/audit?action=SCENARIO_RESET").json()
    assert len(audits) >= 1


def test_three_reproducible_scenarios_differ_appropriately(client):
    cmd_csrf = login_as(client, "commander", "ResqCommander!2026")
    scenarios = client.get("/api/simulation/scenarios").json()
    assert {s["id"] for s in scenarios} == {
        "cyclone_kaveri",
        "blocked_bridge_flood",
        "remote_medical_shortage",
    }

    # 1. Cyclone Kaveri baseline
    r1 = client.post(
        "/api/simulation/reset-demo",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"scenario_id": "cyclone_kaveri"},
    ).json()
    locs_cyclone = {l["code"]: l["severity_score"] for l in client.get("/api/locations").json()}
    disps_cyclone = client.get("/api/dispatches").json()

    # 2. Blocked Bridge Flood Emergency -> DEP-CENTRAL loses helipad/road links, more blocked corridors, caution routes
    r2 = client.post(
        "/api/simulation/reset-demo",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"scenario_id": "blocked_bridge_flood"},
    ).json()
    assert "Blocked Bridge Flood Emergency" in r2["scenario_name"]
    w2 = next(a for a in r2["trace"]["agents"] if a["agent"] == "WeatherAgent")
    assert set(w2["output"]["blocked_corridors"]) >= {
        "COR-BRIDGE-01",
        "COR-RIV-ISL",
        "COR-CEN-COAST",
        "COR-INL-CEN",
    }
    locs_flood = {l["code"]: l["severity_score"] for l in client.get("/api/locations").json()}
    disps_flood = client.get("/api/dispatches").json()
    assert locs_flood["LOC-RIVER"] > locs_cyclone["LOC-RIVER"]
    assert all(d["depot_code"] != "DEP-CENTRAL" or d["vehicle_type"] != "HELICOPTER" for d in disps_flood)

    # 3. Remote Village Medical Shortage -> medical kits network deficit > 0, DEP-AIR prioritized for medical lifts
    r3 = client.post(
        "/api/simulation/reset-demo",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"scenario_id": "remote_medical_shortage"},
    ).json()
    assert "Remote Village Medical Shortage" in r3["scenario_name"]
    s3 = next(a for a in r3["trace"]["agents"] if a["agent"] == "SupplyAgent")
    assert s3["output"]["network_stock_deficits"]["medical_kits"] > 0
    assert s3["output"]["remaining_shortages_after_wave"]["medical_kits"] > 0
    locs_med = {l["code"]: l["severity_score"] for l in client.get("/api/locations").json()}
    assert locs_med["LOC-NORTH"] > locs_cyclone["LOC-NORTH"]
    disps_med = client.get("/api/dispatches").json()
    assert disps_cyclone != disps_flood
    assert disps_flood != disps_med

    # AgentRun IDs must remain strictly monotonic and never be reused across resets
    assert len({r1["id"], r2["id"], r3["id"]}) == 3
    assert r1["id"] < r2["id"] < r3["id"]

    # Every orchestrator dispatch in the active scenario must reference the active AgentRun ID
    orch_med = [d for d in disps_med if d["proposed_by"] == "orchestrator"]
    assert len(orch_med) == r3["dispatches_proposed"]
    assert all(d["agent_run_id"] == r3["id"] for d in orch_med)
    active_runs = client.get("/api/simulation/runs").json()
    assert [run["id"] for run in active_runs] == [r3["id"]]

    # Reproducibility: resetting back to Cyclone Kaveri yields a new ID but identical outputs
    r4 = client.post(
        "/api/simulation/reset-demo",
        headers={"X-CSRF-Token": cmd_csrf},
        json={"scenario_id": "cyclone_kaveri"},
    ).json()
    assert r4["id"] > r3["id"]
    locs_cyclone_repeat = {l["code"]: l["severity_score"] for l in client.get("/api/locations").json()}
    assert locs_cyclone_repeat == locs_cyclone
    disps_cyclone_repeat = client.get("/api/dispatches").json()
    orch_repeat = [d for d in disps_cyclone_repeat if d["proposed_by"] == "orchestrator"]
    assert len(orch_repeat) == r4["dispatches_proposed"]
    assert all(d["agent_run_id"] == r4["id"] for d in orch_repeat)
    assert [
        (d["depot_code"], d["location_code"], d["vehicle_type"], d["distance_km"])
        for d in sorted(disps_cyclone, key=lambda x: (x["priority_rank"], x["location_code"]))
    ] == [
        (d["depot_code"], d["location_code"], d["vehicle_type"], d["distance_km"])
        for d in sorted(disps_cyclone_repeat, key=lambda x: (x["priority_rank"], x["location_code"]))
    ]

    # Normal simulation runs append to agent run history with valid monotonic IDs & dispatch references
    r5 = client.post(
        "/api/simulation/run",
        headers={"X-CSRF-Token": cmd_csrf},
        json={
            "scenario_name": "Cyclone Kaveri — History Check",
            "weather_severity_multiplier": 1.0,
            "max_dispatches": 5,
            "replace_pending_proposals": True,
        },
    ).json()
    assert r5["id"] > r4["id"]
    history_runs = client.get("/api/simulation/runs").json()
    assert [run["id"] for run in history_runs[:2]] == [r5["id"], r4["id"]]
    latest_orch = [d for d in client.get("/api/dispatches").json() if d["proposed_by"] == "orchestrator"]
    assert len(latest_orch) == r5["dispatches_proposed"]
    assert all(d["agent_run_id"] == r5["id"] for d in latest_orch)


def test_sqlite_migration_preserves_foreign_keys_and_repairs_broken_dispatch_fk(tmp_path):
    """Regression test: SQLite agent_runs AUTOINCREMENT migration must never corrupt dispatches FKs."""
    import sqlite3
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from app.database import Base, get_db
    from app.main import create_app, migrate_sqlite_schema
    from app.security import rate_limiter
    from app.seed import seed_database

    db_file = tmp_path / "legacy_broken.db"
    legacy_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(legacy_engine, "connect")
    def _pragma(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    Base.metadata.create_all(bind=legacy_engine)
    LegacySession = sessionmaker(autocommit=False, autoflush=False, bind=legacy_engine, future=True)
    db = LegacySession()
    try:
        seed_database(db)
        audit_count_before = db.execute(
            __import__("sqlalchemy").text("SELECT COUNT(*) FROM audit_logs")
        ).scalar()
    finally:
        db.close()
    legacy_engine.dispose()

    # Simulate legacy DB state: agent_runs without AUTOINCREMENT + dispatches FK referencing agent_runs_old
    raw = sqlite3.connect(db_file)
    raw.execute("PRAGMA foreign_keys=OFF")
    raw.execute("PRAGMA legacy_alter_table=ON")
    agent_ddl = raw.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='agent_runs'"
    ).fetchone()[0].replace(" AUTOINCREMENT", "")
    dispatch_ddl = raw.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='dispatches'"
    ).fetchone()[0].replace("REFERENCES agent_runs (id)", 'REFERENCES "agent_runs_old" (id)')
    raw.execute("DROP INDEX IF EXISTS ix_agent_runs_id")
    raw.execute("ALTER TABLE agent_runs RENAME TO agent_runs_tmp")
    raw.execute(agent_ddl)
    raw.execute("INSERT INTO agent_runs SELECT * FROM agent_runs_tmp")
    raw.execute("DROP TABLE agent_runs_tmp")
    raw.execute("DROP INDEX IF EXISTS ix_dispatches_id")
    raw.execute("DROP INDEX IF EXISTS ix_dispatches_dispatch_code")
    raw.execute("DROP INDEX IF EXISTS ix_dispatches_status")
    raw.execute("ALTER TABLE dispatches RENAME TO dispatches_tmp")
    raw.execute(dispatch_ddl)
    raw.execute("INSERT INTO dispatches SELECT * FROM dispatches_tmp")
    raw.execute("DROP TABLE dispatches_tmp")
    raw.execute("PRAGMA legacy_alter_table=OFF")
    raw.commit()
    raw.close()

    repaired_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(repaired_engine, "connect")
    def _pragma2(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    migrate_sqlite_schema(repaired_engine)

    raw_check = sqlite3.connect(db_file)
    assert raw_check.execute("PRAGMA foreign_key_check").fetchall() == []
    repaired_agent_ddl = raw_check.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='agent_runs'"
    ).fetchone()[0]
    repaired_dispatch_ddl = raw_check.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='dispatches'"
    ).fetchone()[0]
    assert "AUTOINCREMENT" in repaired_agent_ddl.upper()
    assert "agent_runs_old" not in repaired_dispatch_ddl
    assert raw_check.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0] == audit_count_before
    raw_check.close()

    RepairedSession = sessionmaker(autocommit=False, autoflush=False, bind=repaired_engine, future=True)
    app = create_app()

    def override_get_db():
        s = RepairedSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    rate_limiter.reset()
    with TestClient(app) as tc:
        csrf = login_as(tc, "commander", "ResqCommander!2026")
        ids = []
        for sid in ("cyclone_kaveri", "blocked_bridge_flood", "remote_medical_shortage"):
            res = tc.post(
                "/api/simulation/reset-demo",
                headers={"X-CSRF-Token": csrf},
                json={"scenario_id": sid},
            )
            assert res.status_code == 200, res.text
            ids.append(res.json()["id"])
        assert ids[0] < ids[1] < ids[2]
    repaired_engine.dispose()
