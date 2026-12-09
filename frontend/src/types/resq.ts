export type UserRole = "commander" | "operator" | "observer";

export interface User {
  id: number;
  username: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
}

export interface AuthSession {
  user: User;
  csrf_token: string;
  expires_at: string;
}

export interface InventoryItem {
  id: number;
  depot_id: number;
  resource_type: string;
  unit: string;
  quantity_available: number;
  quantity_reserved: number;
  reorder_threshold: number;
  updated_at: string;
}

export interface Depot {
  id: number;
  code: string;
  name: string;
  region: string;
  latitude: number;
  longitude: number;
  has_helipad: boolean;
  fleet_trucks: number;
  fleet_4x4: number;
  fleet_air: number;
  status: string;
  is_simulated: boolean;
  inventory_items: InventoryItem[];
}

export interface SeverityBreakdown {
  weights?: Record<string, number>;
  factors?: Record<string, number>;
  contributions?: Record<string, number>;
  total_score?: number;
  tier?: string;
}

export interface AffectedLocation {
  id: number;
  code: string;
  name: string;
  district: string;
  latitude: number;
  longitude: number;
  population_total: number;
  population_affected: number;
  vulnerable_count: number;
  medical_urgency_index: number;
  infrastructure_damage_index: number;
  shelter_deficit_ratio: number;
  hours_since_resupply: number;
  wind_kph: number;
  rainfall_mm_hr: number;
  flood_depth_m: number;
  visibility_km: number;
  demand_water_liters: number;
  demand_food_rations: number;
  demand_medical_kits: number;
  demand_shelter_kits: number;
  demand_fuel_liters: number;
  severity_score: number;
  severity_tier: "CRITICAL" | "HIGH" | "MODERATE" | "LOW";
  severity_breakdown: SeverityBreakdown;
  access_mode: "ROAD" | "4X4_ONLY" | "AIR_OR_BOAT";
  status: "ACTIVE_EMERGENCY" | "STABILIZING" | "RESUPPLIED";
  is_simulated: boolean;
  updated_at: string;
}

export interface RoadCorridor {
  id: number;
  code: string;
  name: string;
  from_node: string;
  to_node: string;
  distance_km: number;
  base_speed_kph: number;
  status: "OPEN" | "DEGRADED" | "BLOCKED";
  surface_type: string;
  flood_risk_index: number;
  waypoints: [number, number][];
  notes: string;
  is_simulated: boolean;
}

export interface DispatchItem {
  id: number;
  resource_type: string;
  unit: string;
  quantity: number;
}

export interface DeliveryEvent {
  id: number;
  status: string;
  checkpoint: string;
  notes: string;
  recorded_by: string;
  created_at: string;
}

export interface Dispatch {
  id: number;
  dispatch_code: string;
  agent_run_id: number | null;
  depot_id: number;
  depot_code: string;
  depot_name: string;
  location_id: number;
  location_code: string;
  location_name: string;
  vehicle_type: "TRUCK" | "CONVOY_4X4" | "HELICOPTER";
  priority_rank: number;
  severity_score_at_plan: number;
  status:
    | "PENDING_APPROVAL"
    | "APPROVED"
    | "REJECTED"
    | "IN_TRANSIT"
    | "DELAYED"
    | "DELIVERED"
    | "CANCELLED";
  safety_status: "PASS" | "CAUTION" | "BLOCKED";
  safety_notes: string;
  route_summary: string;
  route_coords: [number, number][];
  corridor_codes: string[];
  distance_km: number;
  estimated_hours: number;
  route_risk_score: number;
  rationale: string;
  proposed_by: string;
  approved_by_username: string | null;
  approval_notes: string | null;
  approved_at: string | null;
  dispatched_at: string | null;
  delivered_at: string | null;
  is_simulated: boolean;
  created_at: string;
  items: DispatchItem[];
  events: DeliveryEvent[];
}

export interface RunBriefing {
  source: "gemini" | "deterministic_fallback";
  model: string;
  fallback_reason: string | null;
  grounded_on_simulated_data: boolean;
  generated_at: string;
  executive_summary: string;
  priority_actions: string[];
  supply_shortage_alerts: string[];
  corridor_risks: string[];
  cited_codes: string[];
}

export interface AgentRun {
  id: number;
  scenario_name: string;
  triggered_by_username: string;
  status: string;
  locations_evaluated: number;
  dispatches_proposed: number;
  summary: string;
  trace: {
    is_simulated?: boolean;
    scenario_name?: string;
    weather_severity_multiplier?: number;
    replaced_pending_proposals?: number;
    agents?: Array<{
      step: number;
      agent: string;
      output: Record<string, unknown>;
    }>;
  };
  briefing?: RunBriefing | null;
  duration_ms: number;
  is_simulated: boolean;
  created_at: string;
}

export type ScenarioId =
  | "cyclone_kaveri"
  | "blocked_bridge_flood"
  | "remote_medical_shortage";

export interface ScenarioInfo {
  id: ScenarioId;
  name: string;
  description: string;
  focus: string;
}

export interface AuditLogEntry {
  id: number;
  actor_username: string;
  actor_role: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  status: "SUCCESS" | "DENIED" | "FAILED";
  ip_address: string | null;
  details: Record<string, unknown>;
  created_at: string;
}
