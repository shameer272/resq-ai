import json
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.agents.orchestrator import OrchestrationService
from app.audit import record_audit
from app.models import (
    AffectedLocation,
    AgentRun,
    DeliveryEvent,
    Depot,
    Dispatch,
    DispatchItem,
    InventoryItem,
    RoadCorridor,
    User,
)
from app.scenarios import get_scenario_blueprint
from app.security import hash_password


def seed_database(db: Session) -> None:
    if db.query(User).count() > 0:
        return

    # Hackathon-only demo accounts for judging — not suitable for production deployment.
    commander = User(
        username="commander",
        full_name="Dr. Arjun Rao (Incident Commander)",
        role="commander",
        password_hash=hash_password("ResqCommander!2026"),
        is_active=True,
    )
    operator = User(
        username="operator",
        full_name="Maya Nair (Logistics Operator)",
        role="operator",
        password_hash=hash_password("ResqOperator!2026"),
        is_active=True,
    )
    observer = User(
        username="observer",
        full_name="Liam Chen (Relief Observer)",
        role="observer",
        password_hash=hash_password("ResqObserver!2026"),
        is_active=True,
    )
    db.add_all([commander, operator, observer])
    db.flush()

    seed_scenario_data(
        db,
        commander=commander,
        operator=operator,
        actor=commander,
        action="SCENARIO_SEEDED",
        scenario_id="cyclone_kaveri",
    )


def reset_demo_scenario(
    db: Session,
    actor: User,
    scenario_id: str = "cyclone_kaveri",
    ip_address: str | None = None,
) -> AgentRun:
    """Clears simulated scenario tables while preserving user accounts, sessions, audit logs, and monotonic AgentRun IDs."""
    prev_max_run_id = db.query(func.max(AgentRun.id)).scalar() or 0

    db.query(DeliveryEvent).delete()
    db.query(DispatchItem).delete()
    db.query(Dispatch).delete()
    db.query(AgentRun).delete()
    db.query(RoadCorridor).delete()
    db.query(AffectedLocation).delete()
    db.query(InventoryItem).delete()
    db.query(Depot).delete()
    db.flush()

    # Defense-in-depth: ensure SQLite sqlite_sequence preserves the high-water mark across resets
    if prev_max_run_id > 0 and db.bind is not None and db.bind.dialect.name == "sqlite":
        seq_table = db.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'")
        ).scalar()
        if seq_table:
            current_seq = (
                db.execute(text("SELECT seq FROM sqlite_sequence WHERE name='agent_runs'")).scalar()
                or 0
            )
            if current_seq < prev_max_run_id:
                db.execute(text("DELETE FROM sqlite_sequence WHERE name='agent_runs'"))
                db.execute(
                    text("INSERT INTO sqlite_sequence (name, seq) VALUES ('agent_runs', :seq)"),
                    {"seq": prev_max_run_id},
                )

    commander = db.query(User).filter(User.username == "commander").first() or actor
    operator = db.query(User).filter(User.username == "operator").first() or actor
    return seed_scenario_data(
        db,
        commander=commander,
        operator=operator,
        actor=actor,
        action="SCENARIO_RESET",
        scenario_id=scenario_id,
        ip_address=ip_address or "127.0.0.1",
    )


def seed_scenario_data(
    db: Session,
    *,
    commander: User,
    operator: User,
    actor: User,
    action: str,
    scenario_id: str = "cyclone_kaveri",
    ip_address: str = "127.0.0.1",
) -> AgentRun:
    blueprint = get_scenario_blueprint(scenario_id)

    depot_map: dict[str, Depot] = {}
    for d in blueprint["depots"]:
        depot = Depot(
            code=d["code"],
            name=d["name"],
            region=d["region"],
            latitude=d["latitude"],
            longitude=d["longitude"],
            has_helipad=d["has_helipad"],
            fleet_trucks=d["fleet_trucks"],
            fleet_4x4=d["fleet_4x4"],
            fleet_air=d["fleet_air"],
            status=d["status"],
            is_simulated=True,
        )
        db.add(depot)
        db.flush()
        for rtype, unit, avail, reserved, thresh in d["inventory"]:
            db.add(
                InventoryItem(
                    depot_id=depot.id,
                    resource_type=rtype,
                    unit=unit,
                    quantity_available=avail,
                    quantity_reserved=reserved,
                    reorder_threshold=thresh,
                )
            )
        depot_map[depot.code] = depot

    loc_map: dict[str, AffectedLocation] = {}
    for loc_data in blueprint["locations"]:
        loc = AffectedLocation(**loc_data, is_simulated=True)
        db.add(loc)
        db.flush()
        loc_map[loc.code] = loc

    for c in blueprint["corridors"]:
        db.add(
            RoadCorridor(
                code=c["code"],
                name=c["name"],
                from_node=c["from_node"],
                to_node=c["to_node"],
                distance_km=c["distance_km"],
                base_speed_kph=c["base_speed_kph"],
                status=c["status"],
                surface_type=c["surface_type"],
                flood_risk_index=c["flood_risk_index"],
                waypoints_json=json.dumps(c["waypoints"]),
                notes=c["notes"],
                is_simulated=True,
            )
        )
    db.flush()

    if scenario_id == "cyclone_kaveri":
        now = datetime.now(timezone.utc)
        active_dispatch = Dispatch(
            dispatch_code="DSP-000-ACTIVE",
            agent_run_id=None,
            depot_id=depot_map["DEP-CENTRAL"].id,
            location_id=loc_map["LOC-RIVER"].id,
            vehicle_type="TRUCK",
            priority_rank=1,
            severity_score_at_plan=63.4,
            status="IN_TRANSIT",
            safety_status="PASS",
            safety_notes="Inland levee route verified clear prior to departure.",
            route_summary="DEP-CENTRAL -> COR-INL-CEN -> COR-AIR-INL -> COR-INL-RIV -> LOC-RIVER",
            route_coords_json=json.dumps(
                [
                    [11.748, 79.680],
                    [11.774, 79.552],
                    [11.610, 79.450],
                    [11.505, 79.575],
                    [11.402, 79.692],
                ]
            ),
            corridor_codes_json=json.dumps(["COR-INL-CEN", "COR-AIR-INL", "COR-INL-RIV"]),
            distance_km=74.5,
            estimated_hours=2.1,
            route_risk_score=24.0,
            rationale="Early-wave stabilization convoy carrying water, rations, and medical kits to Chidambaram Lowland Camp.",
            proposed_by="commander",
            approved_by_user_id=commander.id,
            approved_by_username=commander.username,
            approval_notes="Approved for immediate levee dispatch.",
            approved_at=now - timedelta(hours=2),
            dispatched_at=now - timedelta(hours=1, minutes=20),
            is_simulated=True,
        )
        db.add(active_dispatch)
        db.flush()
        db.add_all(
            [
                DispatchItem(dispatch_id=active_dispatch.id, resource_type="water_liters", unit="liters", quantity=3500),
                DispatchItem(dispatch_id=active_dispatch.id, resource_type="food_rations", unit="rations", quantity=1500),
                DispatchItem(dispatch_id=active_dispatch.id, resource_type="medical_kits", unit="kits", quantity=80),
                DispatchItem(dispatch_id=active_dispatch.id, resource_type="shelter_kits", unit="kits", quantity=120),
                DispatchItem(dispatch_id=active_dispatch.id, resource_type="fuel_liters", unit="liters", quantity=800),
            ]
        )
        db.add_all(
            [
                DeliveryEvent(
                    dispatch_id=active_dispatch.id,
                    status="APPROVED",
                    checkpoint="Central Logistics Hub Gate",
                    notes="Manifest verified and inventory reserved.",
                    recorded_by=commander.username,
                    created_at=now - timedelta(hours=2),
                ),
                DeliveryEvent(
                    dispatch_id=active_dispatch.id,
                    status="IN_TRANSIT",
                    checkpoint="Panruti Relief Assembly Checkpoint",
                    notes="Convoy cleared inland highway without delay.",
                    recorded_by=operator.username,
                    created_at=now - timedelta(minutes=50),
                ),
            ]
        )

    record_audit(
        db,
        actor_user_id=actor.id,
        actor_username=actor.username,
        actor_role=actor.role,
        action=action,
        resource_type="system",
        resource_id=blueprint["id"],
        status="SUCCESS",
        ip_address=ip_address,
        details={"scenario_id": blueprint["id"], "scenario": blueprint["name"]},
    )
    db.commit()

    return OrchestrationService().run_simulation(
        db,
        user=actor,
        scenario_name=blueprint["name"],
        weather_severity_multiplier=1.0,
        max_dispatches=5,
        replace_pending_proposals=True,
        ip_address=ip_address,
    )
