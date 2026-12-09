from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    role = Column(String(32), nullable=False)  # commander | operator | observer
    password_hash = Column(String(256), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String(128), unique=True, nullable=False, index=True)
    csrf_token = Column(String(128), nullable=False)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(256), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User")


class Depot(Base):
    __tablename__ = "depots"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    region = Column(String(80), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    has_helipad = Column(Boolean, default=False, nullable=False)
    fleet_trucks = Column(Integer, default=4, nullable=False)
    fleet_4x4 = Column(Integer, default=2, nullable=False)
    fleet_air = Column(Integer, default=0, nullable=False)
    status = Column(String(32), default="OPERATIONAL", nullable=False)  # OPERATIONAL | LIMITED | OFFLINE
    is_simulated = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    inventory_items = relationship("InventoryItem", back_populates="depot", cascade="all, delete-orphan")


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    __table_args__ = (UniqueConstraint("depot_id", "resource_type", name="uq_depot_resource"),)

    id = Column(Integer, primary_key=True, index=True)
    depot_id = Column(Integer, ForeignKey("depots.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_type = Column(String(48), nullable=False)  # water_liters | food_rations | medical_kits | shelter_kits | fuel_liters
    unit = Column(String(24), nullable=False)
    quantity_available = Column(Integer, default=0, nullable=False)
    quantity_reserved = Column(Integer, default=0, nullable=False)
    reorder_threshold = Column(Integer, default=100, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    depot = relationship("Depot", back_populates="inventory_items")


class AffectedLocation(Base):
    __tablename__ = "affected_locations"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    district = Column(String(80), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    population_total = Column(Integer, nullable=False)
    population_affected = Column(Integer, nullable=False)
    vulnerable_count = Column(Integer, default=0, nullable=False)
    medical_urgency_index = Column(Float, default=0.5, nullable=False)  # 0.0 - 1.0
    infrastructure_damage_index = Column(Float, default=0.5, nullable=False)  # 0.0 - 1.0
    shelter_deficit_ratio = Column(Float, default=0.3, nullable=False)  # 0.0 - 1.0
    hours_since_resupply = Column(Float, default=12.0, nullable=False)

    # Simulated weather conditions at location
    wind_kph = Column(Float, default=35.0, nullable=False)
    rainfall_mm_hr = Column(Float, default=12.0, nullable=False)
    flood_depth_m = Column(Float, default=0.4, nullable=False)
    visibility_km = Column(Float, default=5.0, nullable=False)

    # Unmet resource demands
    demand_water_liters = Column(Integer, default=0, nullable=False)
    demand_food_rations = Column(Integer, default=0, nullable=False)
    demand_medical_kits = Column(Integer, default=0, nullable=False)
    demand_shelter_kits = Column(Integer, default=0, nullable=False)
    demand_fuel_liters = Column(Integer, default=0, nullable=False)

    # Deterministic calculated fields
    severity_score = Column(Float, default=0.0, nullable=False)
    severity_tier = Column(String(24), default="LOW", nullable=False)  # CRITICAL | HIGH | MODERATE | LOW
    severity_breakdown_json = Column(Text, default="{}", nullable=False)

    access_mode = Column(String(32), default="ROAD", nullable=False)  # ROAD | 4X4_ONLY | AIR_OR_BOAT
    status = Column(String(32), default="ACTIVE_EMERGENCY", nullable=False)  # ACTIVE_EMERGENCY | STABILIZING | RESUPPLIED
    is_simulated = Column(Boolean, default=True, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class RoadCorridor(Base):
    __tablename__ = "road_corridors"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(120), nullable=False)
    from_node = Column(String(32), nullable=False, index=True)  # depot or location code
    to_node = Column(String(32), nullable=False, index=True)
    distance_km = Column(Float, nullable=False)
    base_speed_kph = Column(Float, default=45.0, nullable=False)
    status = Column(String(32), default="OPEN", nullable=False)  # OPEN | DEGRADED | BLOCKED
    surface_type = Column(String(32), default="PAVED", nullable=False)  # PAVED | GRAVEL | AIR_CORRIDOR
    flood_risk_index = Column(Float, default=0.1, nullable=False)  # 0.0 - 1.0
    waypoints_json = Column(Text, default="[]", nullable=False)
    notes = Column(String(256), default="", nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = {"sqlite_autoincrement": True}

    id = Column(Integer, primary_key=True, index=True)
    scenario_name = Column(String(120), nullable=False)
    triggered_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    triggered_by_username = Column(String(64), nullable=False)
    status = Column(String(32), default="COMPLETED", nullable=False)
    locations_evaluated = Column(Integer, default=0, nullable=False)
    dispatches_proposed = Column(Integer, default=0, nullable=False)
    summary = Column(Text, nullable=False)
    trace_json = Column(Text, nullable=False)
    briefing_json = Column(Text, nullable=True)
    duration_ms = Column(Integer, default=0, nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Dispatch(Base):
    __tablename__ = "dispatches"

    id = Column(Integer, primary_key=True, index=True)
    dispatch_code = Column(String(32), unique=True, nullable=False, index=True)
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id"), nullable=True)
    depot_id = Column(Integer, ForeignKey("depots.id"), nullable=False)
    location_id = Column(Integer, ForeignKey("affected_locations.id"), nullable=False)
    vehicle_type = Column(String(32), nullable=False)  # TRUCK | CONVOY_4X4 | HELICOPTER
    priority_rank = Column(Integer, default=1, nullable=False)
    severity_score_at_plan = Column(Float, default=0.0, nullable=False)

    status = Column(String(32), default="PENDING_APPROVAL", nullable=False, index=True)
    # PENDING_APPROVAL | APPROVED | REJECTED | IN_TRANSIT | DELAYED | DELIVERED | CANCELLED

    safety_status = Column(String(24), default="PASS", nullable=False)  # PASS | CAUTION | BLOCKED
    safety_notes = Column(Text, default="", nullable=False)

    route_summary = Column(String(256), nullable=False)
    route_coords_json = Column(Text, default="[]", nullable=False)
    corridor_codes_json = Column(Text, default="[]", nullable=False)
    distance_km = Column(Float, default=0.0, nullable=False)
    estimated_hours = Column(Float, default=0.0, nullable=False)
    route_risk_score = Column(Float, default=0.0, nullable=False)

    rationale = Column(Text, nullable=False)
    proposed_by = Column(String(64), default="orchestrator", nullable=False)
    approved_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_by_username = Column(String(64), nullable=True)
    approval_notes = Column(Text, nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    dispatched_at = Column(DateTime(timezone=True), nullable=True)
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    depot = relationship("Depot")
    location = relationship("AffectedLocation")
    items = relationship("DispatchItem", back_populates="dispatch", cascade="all, delete-orphan")
    events = relationship("DeliveryEvent", back_populates="dispatch", cascade="all, delete-orphan", order_by="DeliveryEvent.created_at")


class DispatchItem(Base):
    __tablename__ = "dispatch_items"

    id = Column(Integer, primary_key=True, index=True)
    dispatch_id = Column(Integer, ForeignKey("dispatches.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_type = Column(String(48), nullable=False)
    unit = Column(String(24), nullable=False)
    quantity = Column(Integer, nullable=False)

    dispatch = relationship("Dispatch", back_populates="items")


class DeliveryEvent(Base):
    __tablename__ = "delivery_events"

    id = Column(Integer, primary_key=True, index=True)
    dispatch_id = Column(Integer, ForeignKey("dispatches.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), nullable=False)
    checkpoint = Column(String(120), nullable=False)
    notes = Column(Text, default="", nullable=False)
    recorded_by = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    dispatch = relationship("Dispatch", back_populates="events")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    actor_username = Column(String(64), nullable=False)
    actor_role = Column(String(32), nullable=False)
    action = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(48), nullable=False)
    resource_id = Column(String(64), nullable=True)
    status = Column(String(24), nullable=False)  # SUCCESS | DENIED | FAILED
    ip_address = Column(String(64), nullable=True)
    details_json = Column(Text, default="{}", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
