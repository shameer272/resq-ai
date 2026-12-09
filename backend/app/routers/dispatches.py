import json
import secrets
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, joinedload

from app.agents.risk import compute_location_severity
from app.agents.routing import RoutePlanningAgent
from app.agents.safety import SafetyAgent
from app.agents.supply import RESOURCE_META
from app.agents.weather import WeatherAgent
from app.audit import record_audit
from app.database import get_db
from app.models import (
    AffectedLocation,
    DeliveryEvent,
    Depot,
    Dispatch,
    DispatchItem,
    InventoryItem,
    RoadCorridor,
    User,
)
from app.schemas import (
    DeliveryStatusUpdateRequest,
    DispatchApprovalRequest,
    DispatchCreateRequest,
    DispatchOut,
)
from app.security import get_client_ip, get_current_user, require_roles

router = APIRouter(prefix="/api/dispatches", tags=["dispatches"])


ALLOWED_DELIVERY_TRANSITIONS = {
    "APPROVED": {"IN_TRANSIT", "CANCELLED"},
    "IN_TRANSIT": {"DELAYED", "DELIVERED", "CANCELLED"},
    "DELAYED": {"IN_TRANSIT", "DELIVERED", "CANCELLED"},
}


def serialize_dispatch(d: Dispatch) -> DispatchOut:
    try:
        coords = json.loads(d.route_coords_json or "[]")
    except json.JSONDecodeError:
        coords = []
    try:
        corridor_codes = json.loads(d.corridor_codes_json or "[]")
    except json.JSONDecodeError:
        corridor_codes = []

    return DispatchOut(
        id=d.id,
        dispatch_code=d.dispatch_code,
        agent_run_id=d.agent_run_id,
        depot_id=d.depot_id,
        depot_code=d.depot.code,
        depot_name=d.depot.name,
        location_id=d.location_id,
        location_code=d.location.code,
        location_name=d.location.name,
        vehicle_type=d.vehicle_type,
        priority_rank=d.priority_rank,
        severity_score_at_plan=d.severity_score_at_plan,
        status=d.status,
        safety_status=d.safety_status,
        safety_notes=d.safety_notes,
        route_summary=d.route_summary,
        route_coords=coords,
        corridor_codes=corridor_codes,
        distance_km=d.distance_km,
        estimated_hours=d.estimated_hours,
        route_risk_score=d.route_risk_score,
        rationale=d.rationale,
        proposed_by=d.proposed_by,
        approved_by_username=d.approved_by_username,
        approval_notes=d.approval_notes,
        approved_at=d.approved_at,
        dispatched_at=d.dispatched_at,
        delivered_at=d.delivered_at,
        is_simulated=d.is_simulated,
        created_at=d.created_at,
        items=d.items,
        events=d.events,
    )


def _load_dispatch(db: Session, dispatch_id: int) -> Dispatch:
    dispatch = (
        db.query(Dispatch)
        .options(
            joinedload(Dispatch.depot),
            joinedload(Dispatch.location),
            joinedload(Dispatch.items),
            joinedload(Dispatch.events),
        )
        .filter(Dispatch.id == dispatch_id)
        .first()
    )
    if not dispatch:
        raise HTTPException(status_code=404, detail="Dispatch not found")
    return dispatch


@router.get("", response_model=List[DispatchOut])
def list_dispatches(
    limit: int = Query(default=100, ge=1, le=500),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Dispatch)
        .options(
            joinedload(Dispatch.depot),
            joinedload(Dispatch.location),
            joinedload(Dispatch.items),
            joinedload(Dispatch.events),
        )
        .order_by(Dispatch.created_at.desc(), Dispatch.priority_rank.asc())
        .limit(limit)
        .all()
    )
    return [serialize_dispatch(r) for r in rows]


@router.post("", response_model=DispatchOut, status_code=status.HTTP_201_CREATED)
def create_manual_dispatch(
    payload: DispatchCreateRequest,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    depot = (
        db.query(Depot)
        .options(joinedload(Depot.inventory_items))
        .filter(Depot.id == payload.depot_id)
        .first()
    )
    location = db.query(AffectedLocation).filter(AffectedLocation.id == payload.location_id).first()
    if not depot or not location:
        raise HTTPException(status_code=404, detail="Depot or location not found")

    # Validate duplicate resource types
    seen_types = set()
    for item in payload.items:
        if item.resource_type in seen_types:
            raise HTTPException(status_code=422, detail=f"Duplicate resource_type '{item.resource_type}'")
        seen_types.add(item.resource_type)

    stock_map = {inv.resource_type: inv.quantity_available for inv in depot.inventory_items}
    for item in payload.items:
        avail = stock_map.get(item.resource_type, 0)
        if item.quantity > avail:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient {item.resource_type} at {depot.code}: requested {item.quantity}, available {avail}",
            )

    corridors = db.query(RoadCorridor).all()
    depots = db.query(Depot).all()
    locations = db.query(AffectedLocation).all()
    node_coords = {d.code: (d.latitude, d.longitude) for d in depots}
    for l in locations:
        node_coords[l.code] = (l.latitude, l.longitude)

    w_res = WeatherAgent().evaluate([location], corridors, multiplier=1.0)
    weather = w_res["assessments"][location.code]
    route = RoutePlanningAgent().find_best_route(
        depot=depot,
        location=location,
        corridors=corridors,
        node_coords=node_coords,
        weather=weather,
        vehicle_type=payload.vehicle_type,
    )
    safety = SafetyAgent().evaluate(location, route, weather, payload.vehicle_type)
    if safety.status == "BLOCKED":
        raise HTTPException(status_code=400, detail=f"Safety check blocked dispatch: {safety.notes}")

    code = f"DSP-MAN-{secrets.token_hex(3).upper()}"
    dispatch = Dispatch(
        dispatch_code=code,
        depot_id=depot.id,
        location_id=location.id,
        vehicle_type=payload.vehicle_type,
        priority_rank=1,
        severity_score_at_plan=location.severity_score,
        status="PENDING_APPROVAL",
        safety_status=safety.status,
        safety_notes=safety.notes,
        route_summary=route.route_summary,
        route_coords_json=json.dumps(route.route_coords),
        corridor_codes_json=json.dumps(route.corridor_codes),
        distance_km=route.distance_km,
        estimated_hours=route.estimated_hours,
        route_risk_score=route.route_risk_score,
        rationale=payload.rationale,
        proposed_by=user.username,
        is_simulated=True,
    )
    db.add(dispatch)
    db.flush()

    for item in payload.items:
        unit, _ = RESOURCE_META[item.resource_type]
        db.add(
            DispatchItem(
                dispatch_id=dispatch.id,
                resource_type=item.resource_type,
                unit=unit,
                quantity=item.quantity,
            )
        )

    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="DISPATCH_CREATED",
        resource_type="dispatch",
        resource_id=dispatch.dispatch_code,
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={"depot": depot.code, "location": location.code, "vehicle_type": payload.vehicle_type},
    )
    db.commit()
    return serialize_dispatch(_load_dispatch(db, dispatch.id))


@router.post("/{dispatch_id}/approve", response_model=DispatchOut)
def approve_or_reject_dispatch(
    dispatch_id: int,
    payload: DispatchApprovalRequest,
    request: Request,
    user: User = Depends(require_roles(["commander"])),
    db: Session = Depends(get_db),
):
    dispatch = _load_dispatch(db, dispatch_id)
    if dispatch.status != "PENDING_APPROVAL":
        raise HTTPException(
            status_code=400,
            detail=f"Dispatch is '{dispatch.status}' and cannot be approved/rejected",
        )

    now = datetime.now(timezone.utc)
    if payload.decision == "REJECT":
        dispatch.status = "REJECTED"
        dispatch.approved_by_user_id = user.id
        dispatch.approved_by_username = user.username
        dispatch.approval_notes = payload.notes
        dispatch.approved_at = now
        db.add(
            DeliveryEvent(
                dispatch_id=dispatch.id,
                status="REJECTED",
                checkpoint=f"{dispatch.depot.name} Command Desk",
                notes=payload.notes,
                recorded_by=user.username,
            )
        )
        record_audit(
            db,
            actor_user_id=user.id,
            actor_username=user.username,
            actor_role=user.role,
            action="DISPATCH_REJECTED",
            resource_type="dispatch",
            resource_id=dispatch.dispatch_code,
            status="SUCCESS",
            ip_address=get_client_ip(request),
            details={"notes": payload.notes},
        )
        db.commit()
        return serialize_dispatch(_load_dispatch(db, dispatch.id))

    if dispatch.safety_status == "BLOCKED":
        raise HTTPException(status_code=400, detail="Cannot approve a dispatch whose safety check is BLOCKED")
    if dispatch.depot.status == "OFFLINE":
        raise HTTPException(status_code=409, detail=f"Origin depot {dispatch.depot.code} is currently OFFLINE")

    # Atomically verify and reserve inventory at depot
    inv_rows = (
        db.query(InventoryItem)
        .filter(InventoryItem.depot_id == dispatch.depot_id)
        .all()
    )
    inv_map = {row.resource_type: row for row in inv_rows}

    for item in dispatch.items:
        inv = inv_map.get(item.resource_type)
        if not inv or inv.quantity_available < item.quantity:
            avail = inv.quantity_available if inv else 0
            raise HTTPException(
                status_code=409,
                detail=f"Insufficient {item.resource_type} at {dispatch.depot.code} (available {avail}, needed {item.quantity})",
            )

    for item in dispatch.items:
        inv = inv_map[item.resource_type]
        inv.quantity_available -= item.quantity
        inv.quantity_reserved += item.quantity

    dispatch.status = "APPROVED"
    dispatch.approved_by_user_id = user.id
    dispatch.approved_by_username = user.username
    dispatch.approval_notes = payload.notes
    dispatch.approved_at = now

    db.add(
        DeliveryEvent(
            dispatch_id=dispatch.id,
            status="APPROVED",
            checkpoint=f"{dispatch.depot.name} Staging Bay",
            notes=payload.notes,
            recorded_by=user.username,
        )
    )
    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="DISPATCH_APPROVED",
        resource_type="dispatch",
        resource_id=dispatch.dispatch_code,
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={
            "depot": dispatch.depot.code,
            "location": dispatch.location.code,
            "notes": payload.notes,
            "items": [{"type": i.resource_type, "qty": i.quantity} for i in dispatch.items],
        },
    )
    db.commit()
    return serialize_dispatch(_load_dispatch(db, dispatch.id))


@router.post("/{dispatch_id}/status", response_model=DispatchOut)
def update_delivery_status(
    dispatch_id: int,
    payload: DeliveryStatusUpdateRequest,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    dispatch = _load_dispatch(db, dispatch_id)
    allowed_next = ALLOWED_DELIVERY_TRANSITIONS.get(dispatch.status, set())
    if payload.status not in allowed_next:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status transition from '{dispatch.status}' to '{payload.status}'",
        )

    now = datetime.now(timezone.utc)
    prev_status = dispatch.status
    dispatch.status = payload.status

    if payload.status == "IN_TRANSIT" and dispatch.dispatched_at is None:
        dispatch.dispatched_at = now

    inv_rows = db.query(InventoryItem).filter(InventoryItem.depot_id == dispatch.depot_id).all()
    inv_map = {row.resource_type: row for row in inv_rows}

    if payload.status == "CANCELLED":
        for item in dispatch.items:
            inv = inv_map.get(item.resource_type)
            if inv:
                release_qty = min(inv.quantity_reserved, item.quantity)
                inv.quantity_reserved -= release_qty
                inv.quantity_available += release_qty

    elif payload.status == "DELIVERED":
        dispatch.delivered_at = now
        loc = dispatch.location
        for item in dispatch.items:
            inv = inv_map.get(item.resource_type)
            if inv:
                inv.quantity_reserved = max(0, inv.quantity_reserved - item.quantity)

            if item.resource_type == "water_liters":
                loc.demand_water_liters = max(0, loc.demand_water_liters - item.quantity)
            elif item.resource_type == "food_rations":
                loc.demand_food_rations = max(0, loc.demand_food_rations - item.quantity)
            elif item.resource_type == "medical_kits":
                loc.demand_medical_kits = max(0, loc.demand_medical_kits - item.quantity)
            elif item.resource_type == "shelter_kits":
                loc.demand_shelter_kits = max(0, loc.demand_shelter_kits - item.quantity)
            elif item.resource_type == "fuel_liters":
                loc.demand_fuel_liters = max(0, loc.demand_fuel_liters - item.quantity)

        loc.hours_since_resupply = 0.0
        remaining_demand = (
            loc.demand_water_liters
            + loc.demand_food_rations
            + loc.demand_medical_kits
            + loc.demand_shelter_kits
            + loc.demand_fuel_liters
        )
        loc.status = "RESUPPLIED" if remaining_demand == 0 else "STABILIZING"

        corridors = db.query(RoadCorridor).all()
        w_res = WeatherAgent().evaluate([loc], corridors, multiplier=1.0)
        sev = compute_location_severity(loc, w_res["assessments"][loc.code].weather_hazard_index)
        loc.severity_score = sev["score"]
        loc.severity_tier = sev["tier"]
        loc.severity_breakdown_json = json.dumps(sev["breakdown"])

    db.add(
        DeliveryEvent(
            dispatch_id=dispatch.id,
            status=payload.status,
            checkpoint=payload.checkpoint,
            notes=payload.notes,
            recorded_by=user.username,
        )
    )
    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="DELIVERY_STATUS_UPDATED",
        resource_type="dispatch",
        resource_id=dispatch.dispatch_code,
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={
            "from_status": prev_status,
            "to_status": payload.status,
            "checkpoint": payload.checkpoint,
            "notes": payload.notes,
        },
    )
    db.commit()
    return serialize_dispatch(_load_dispatch(db, dispatch.id))
