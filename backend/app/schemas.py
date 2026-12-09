from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


RoleType = Literal["commander", "operator", "observer"]
ResourceType = Literal[
    "water_liters",
    "food_rations",
    "medical_kits",
    "shelter_kits",
    "fuel_liters",
]
VehicleType = Literal["TRUCK", "CONVOY_4X4", "HELICOPTER"]
AccessModeType = Literal["ROAD", "4X4_ONLY", "AIR_OR_BOAT"]
LocationStatusType = Literal["ACTIVE_EMERGENCY", "STABILIZING", "RESUPPLIED"]
CorridorStatusType = Literal["OPEN", "DEGRADED", "BLOCKED"]
DispatchStatusType = Literal[
    "PENDING_APPROVAL",
    "APPROVED",
    "REJECTED",
    "IN_TRANSIT",
    "DELAYED",
    "DELIVERED",
    "CANCELLED",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


# --- Auth ---
class LoginRequest(StrictModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class AuthSessionOut(BaseModel):
    user: UserOut
    csrf_token: str
    expires_at: datetime


# --- Inventory & Depots ---
class InventoryItemOut(BaseModel):
    id: int
    depot_id: int
    resource_type: str
    unit: str
    quantity_available: int
    quantity_reserved: int
    reorder_threshold: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DepotOut(BaseModel):
    id: int
    code: str
    name: str
    region: str
    latitude: float
    longitude: float
    has_helipad: bool
    fleet_trucks: int
    fleet_4x4: int
    fleet_air: int
    status: str
    is_simulated: bool
    inventory_items: List[InventoryItemOut]

    model_config = ConfigDict(from_attributes=True)


class InventoryAdjustRequest(StrictModel):
    delta: int = Field(ge=-100000, le=100000)
    reason: str = Field(min_length=3, max_length=200)

    @field_validator("delta")
    @classmethod
    def delta_nonzero(cls, v: int) -> int:
        if v == 0:
            raise ValueError("Adjustment delta must be non-zero")
        return v


# --- Locations ---
class LocationCreateRequest(StrictModel):
    code: str = Field(min_length=3, max_length=24, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=3, max_length=120)
    district: str = Field(min_length=2, max_length=80)
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    population_total: int = Field(ge=10, le=10_000_000)
    population_affected: int = Field(ge=0, le=10_000_000)
    vulnerable_count: int = Field(ge=0, le=10_000_000)
    medical_urgency_index: float = Field(ge=0.0, le=1.0)
    infrastructure_damage_index: float = Field(ge=0.0, le=1.0)
    shelter_deficit_ratio: float = Field(ge=0.0, le=1.0)
    hours_since_resupply: float = Field(ge=0.0, le=500.0)
    wind_kph: float = Field(ge=0.0, le=350.0)
    rainfall_mm_hr: float = Field(ge=0.0, le=300.0)
    flood_depth_m: float = Field(ge=0.0, le=15.0)
    visibility_km: float = Field(ge=0.05, le=50.0)
    demand_water_liters: int = Field(ge=0, le=1_000_000)
    demand_food_rations: int = Field(ge=0, le=1_000_000)
    demand_medical_kits: int = Field(ge=0, le=100_000)
    demand_shelter_kits: int = Field(ge=0, le=100_000)
    demand_fuel_liters: int = Field(ge=0, le=500_000)
    access_mode: AccessModeType = "ROAD"


class LocationUpdateRequest(StrictModel):
    population_affected: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    medical_urgency_index: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    infrastructure_damage_index: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    shelter_deficit_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    hours_since_resupply: Optional[float] = Field(default=None, ge=0.0, le=500.0)
    wind_kph: Optional[float] = Field(default=None, ge=0.0, le=350.0)
    rainfall_mm_hr: Optional[float] = Field(default=None, ge=0.0, le=300.0)
    flood_depth_m: Optional[float] = Field(default=None, ge=0.0, le=15.0)
    visibility_km: Optional[float] = Field(default=None, ge=0.05, le=50.0)
    demand_water_liters: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    demand_food_rations: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    demand_medical_kits: Optional[int] = Field(default=None, ge=0, le=100_000)
    demand_shelter_kits: Optional[int] = Field(default=None, ge=0, le=100_000)
    demand_fuel_liters: Optional[int] = Field(default=None, ge=0, le=500_000)
    access_mode: Optional[AccessModeType] = None
    status: Optional[LocationStatusType] = None


class LocationOut(BaseModel):
    id: int
    code: str
    name: str
    district: str
    latitude: float
    longitude: float
    population_total: int
    population_affected: int
    vulnerable_count: int
    medical_urgency_index: float
    infrastructure_damage_index: float
    shelter_deficit_ratio: float
    hours_since_resupply: float
    wind_kph: float
    rainfall_mm_hr: float
    flood_depth_m: float
    visibility_km: float
    demand_water_liters: int
    demand_food_rations: int
    demand_medical_kits: int
    demand_shelter_kits: int
    demand_fuel_liters: int
    severity_score: float
    severity_tier: str
    severity_breakdown: Dict[str, Any]
    access_mode: str
    status: str
    is_simulated: bool
    updated_at: datetime


class CorridorOut(BaseModel):
    id: int
    code: str
    name: str
    from_node: str
    to_node: str
    distance_km: float
    base_speed_kph: float
    status: str
    surface_type: str
    flood_risk_index: float
    waypoints: List[List[float]]
    notes: str
    is_simulated: bool


class CorridorStatusUpdateRequest(StrictModel):
    status: CorridorStatusType
    notes: str = Field(default="", max_length=256)


# --- Dispatches & Tracking ---
class DispatchItemInput(StrictModel):
    resource_type: ResourceType
    quantity: int = Field(gt=0, le=500_000)


class DispatchCreateRequest(StrictModel):
    depot_id: int = Field(gt=0)
    location_id: int = Field(gt=0)
    vehicle_type: VehicleType
    items: List[DispatchItemInput] = Field(min_length=1, max_length=5)
    rationale: str = Field(min_length=5, max_length=500)


class DispatchApprovalRequest(StrictModel):
    decision: Literal["APPROVE", "REJECT"]
    notes: str = Field(min_length=3, max_length=400)


class DeliveryStatusUpdateRequest(StrictModel):
    status: Literal["IN_TRANSIT", "DELAYED", "DELIVERED", "CANCELLED"]
    checkpoint: str = Field(min_length=2, max_length=120)
    notes: str = Field(default="", max_length=400)


class DispatchItemOut(BaseModel):
    id: int
    resource_type: str
    unit: str
    quantity: int

    model_config = ConfigDict(from_attributes=True)


class DeliveryEventOut(BaseModel):
    id: int
    status: str
    checkpoint: str
    notes: str
    recorded_by: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DispatchOut(BaseModel):
    id: int
    dispatch_code: str
    agent_run_id: Optional[int]
    depot_id: int
    depot_code: str
    depot_name: str
    location_id: int
    location_code: str
    location_name: str
    vehicle_type: str
    priority_rank: int
    severity_score_at_plan: float
    status: str
    safety_status: str
    safety_notes: str
    route_summary: str
    route_coords: List[List[float]]
    corridor_codes: List[str]
    distance_km: float
    estimated_hours: float
    route_risk_score: float
    rationale: str
    proposed_by: str
    approved_by_username: Optional[str]
    approval_notes: Optional[str]
    approved_at: Optional[datetime]
    dispatched_at: Optional[datetime]
    delivered_at: Optional[datetime]
    is_simulated: bool
    created_at: datetime
    items: List[DispatchItemOut]
    events: List[DeliveryEventOut]


# --- Simulation & Agents ---
class SimulationRunRequest(StrictModel):
    scenario_name: str = Field(default="Cyclone Kaveri — Coastal Delta Flood Response", min_length=3, max_length=120)
    weather_severity_multiplier: float = Field(default=1.0, ge=0.5, le=2.0)
    max_dispatches: int = Field(default=5, ge=1, le=12)
    replace_pending_proposals: bool = True


class ScenarioResetRequest(StrictModel):
    scenario_id: Literal[
        "cyclone_kaveri",
        "blocked_bridge_flood",
        "remote_medical_shortage",
    ] = "cyclone_kaveri"


class ScenarioInfoOut(BaseModel):
    id: str
    name: str
    description: str
    focus: str


class AgentRunOut(BaseModel):
    id: int
    scenario_name: str
    triggered_by_username: str
    status: str
    locations_evaluated: int
    dispatches_proposed: int
    summary: str
    trace: Dict[str, Any]
    briefing: Optional[Dict[str, Any]] = None
    duration_ms: int
    is_simulated: bool
    created_at: datetime


# --- Audit Logs ---
class AuditLogOut(BaseModel):
    id: int
    actor_username: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: Optional[str]
    status: str
    ip_address: Optional[str]
    details: Dict[str, Any]
    created_at: datetime
