import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.agents.risk import compute_location_severity
from app.agents.weather import WeatherAgent
from app.audit import record_audit
from app.database import get_db
from app.models import AffectedLocation, RoadCorridor, User
from app.schemas import (
    CorridorOut,
    CorridorStatusUpdateRequest,
    LocationCreateRequest,
    LocationOut,
    LocationUpdateRequest,
)
from app.security import get_client_ip, get_current_user, require_roles

router = APIRouter(prefix="/api", tags=["locations"])


def serialize_location(loc: AffectedLocation) -> LocationOut:
    try:
        breakdown = json.loads(loc.severity_breakdown_json or "{}")
    except json.JSONDecodeError:
        breakdown = {}
    return LocationOut(
        id=loc.id,
        code=loc.code,
        name=loc.name,
        district=loc.district,
        latitude=loc.latitude,
        longitude=loc.longitude,
        population_total=loc.population_total,
        population_affected=loc.population_affected,
        vulnerable_count=loc.vulnerable_count,
        medical_urgency_index=loc.medical_urgency_index,
        infrastructure_damage_index=loc.infrastructure_damage_index,
        shelter_deficit_ratio=loc.shelter_deficit_ratio,
        hours_since_resupply=loc.hours_since_resupply,
        wind_kph=loc.wind_kph,
        rainfall_mm_hr=loc.rainfall_mm_hr,
        flood_depth_m=loc.flood_depth_m,
        visibility_km=loc.visibility_km,
        demand_water_liters=loc.demand_water_liters,
        demand_food_rations=loc.demand_food_rations,
        demand_medical_kits=loc.demand_medical_kits,
        demand_shelter_kits=loc.demand_shelter_kits,
        demand_fuel_liters=loc.demand_fuel_liters,
        severity_score=loc.severity_score,
        severity_tier=loc.severity_tier,
        severity_breakdown=breakdown,
        access_mode=loc.access_mode,
        status=loc.status,
        is_simulated=loc.is_simulated,
        updated_at=loc.updated_at,
    )


def _recompute_single_severity(loc: AffectedLocation, corridors: List[RoadCorridor]) -> None:
    w_res = WeatherAgent().evaluate([loc], corridors, multiplier=1.0)
    w_assessment = w_res["assessments"][loc.code]
    sev = compute_location_severity(loc, w_assessment.weather_hazard_index)
    loc.severity_score = sev["score"]
    loc.severity_tier = sev["tier"]
    loc.severity_breakdown_json = json.dumps(sev["breakdown"])


@router.get("/locations", response_model=List[LocationOut])
def list_locations(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AffectedLocation)
        .order_by(AffectedLocation.severity_score.desc(), AffectedLocation.code.asc())
        .all()
    )
    return [serialize_location(r) for r in rows]


@router.post("/locations", response_model=LocationOut, status_code=status.HTTP_201_CREATED)
def create_location(
    payload: LocationCreateRequest,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    if payload.population_affected > payload.population_total:
        raise HTTPException(status_code=422, detail="population_affected cannot exceed population_total")
    if payload.vulnerable_count > payload.population_affected:
        raise HTTPException(status_code=422, detail="vulnerable_count cannot exceed population_affected")

    existing = db.query(AffectedLocation).filter(AffectedLocation.code == payload.code).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"Location code '{payload.code}' already exists")

    loc = AffectedLocation(**payload.model_dump(), is_simulated=True)
    corridors = db.query(RoadCorridor).all()
    _recompute_single_severity(loc, corridors)
    db.add(loc)
    db.flush()

    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="LOCATION_CREATED",
        resource_type="affected_location",
        resource_id=loc.code,
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={"severity_score": loc.severity_score, "district": loc.district},
    )
    db.commit()
    db.refresh(loc)
    return serialize_location(loc)


@router.patch("/locations/{location_id}", response_model=LocationOut)
def update_location(
    location_id: int,
    payload: LocationUpdateRequest,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    loc = db.query(AffectedLocation).filter(AffectedLocation.id == location_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Location not found")

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="No update fields provided")

    if "population_affected" in updates and updates["population_affected"] > loc.population_total:
        raise HTTPException(status_code=422, detail="population_affected cannot exceed population_total")

    new_affected = updates.get("population_affected", loc.population_affected)
    new_vulnerable = updates.get("vulnerable_count", loc.vulnerable_count)
    if new_vulnerable > new_affected:
        raise HTTPException(status_code=422, detail="vulnerable_count cannot exceed population_affected")

    for field, value in updates.items():
        setattr(loc, field, value)

    corridors = db.query(RoadCorridor).all()
    _recompute_single_severity(loc, corridors)

    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="LOCATION_UPDATED",
        resource_type="affected_location",
        resource_id=loc.code,
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={"updated_fields": list(updates.keys()), "new_severity_score": loc.severity_score},
    )
    db.commit()
    db.refresh(loc)
    return serialize_location(loc)


@router.get("/corridors", response_model=List[CorridorOut])
def list_corridors(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.query(RoadCorridor).order_by(RoadCorridor.code).all()
    out: List[CorridorOut] = []
    for c in rows:
        try:
            pts = json.loads(c.waypoints_json or "[]")
        except json.JSONDecodeError:
            pts = []
        out.append(
            CorridorOut(
                id=c.id,
                code=c.code,
                name=c.name,
                from_node=c.from_node,
                to_node=c.to_node,
                distance_km=c.distance_km,
                base_speed_kph=c.base_speed_kph,
                status=c.status,
                surface_type=c.surface_type,
                flood_risk_index=c.flood_risk_index,
                waypoints=pts,
                notes=c.notes,
                is_simulated=c.is_simulated,
            )
        )
    return out


@router.patch("/corridors/{corridor_id}", response_model=CorridorOut)
def update_corridor_status(
    corridor_id: int,
    payload: CorridorStatusUpdateRequest,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    corr = db.query(RoadCorridor).filter(RoadCorridor.id == corridor_id).first()
    if not corr:
        raise HTTPException(status_code=404, detail="Corridor not found")

    prev_status = corr.status
    corr.status = payload.status
    if payload.notes:
        corr.notes = payload.notes

    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="CORRIDOR_STATUS_UPDATED",
        resource_type="road_corridor",
        resource_id=corr.code,
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={"from_status": prev_status, "to_status": corr.status, "notes": corr.notes},
    )
    db.commit()
    db.refresh(corr)
    return CorridorOut(
        id=corr.id,
        code=corr.code,
        name=corr.name,
        from_node=corr.from_node,
        to_node=corr.to_node,
        distance_km=corr.distance_km,
        base_speed_kph=corr.base_speed_kph,
        status=corr.status,
        surface_type=corr.surface_type,
        flood_risk_index=corr.flood_risk_index,
        waypoints=json.loads(corr.waypoints_json or "[]"),
        notes=corr.notes,
        is_simulated=corr.is_simulated,
    )
