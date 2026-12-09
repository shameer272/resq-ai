import type {
  AffectedLocation,
  AgentRun,
  AuditLogEntry,
  AuthSession,
  Depot,
  Dispatch,
  InventoryItem,
  RoadCorridor,
  ScenarioId,
  ScenarioInfo,
} from "@/types/resq";

function resolveApiBase(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  if (typeof window !== "undefined") {
    try {
      const url = new URL(configured);
      if (
        (url.hostname === "localhost" || url.hostname === "127.0.0.1") &&
        (window.location.hostname === "localhost" ||
          window.location.hostname === "127.0.0.1")
      ) {
        url.hostname = window.location.hostname;
        return url.toString().replace(/\/$/, "");
      }
    } catch {
      // ignore invalid URL and use configured default
    }
  }
  return configured;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

let inMemoryCsrfToken: string | null = null;

export function setCsrfToken(token: string | null) {
  inMemoryCsrfToken = token;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && inMemoryCsrfToken) {
    headers.set("X-CSRF-Token", inMemoryCsrfToken);
  }

  const res = await fetch(`${resolveApiBase()}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      } else if (Array.isArray(errBody?.detail)) {
        detail = errBody.detail
          .map((d: { loc?: unknown[]; msg?: string }) => d.msg || "Validation error")
          .join("; ");
      }
    } catch {
      // ignore non-json error
    }
    throw new ApiError(detail, res.status);
  }

  return res.json() as Promise<T>;
}

export const api = {
  async login(username: string, password: string): Promise<AuthSession> {
    const data = await apiFetch<AuthSession>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setCsrfToken(data.csrf_token);
    return data;
  },

  async me(): Promise<AuthSession> {
    const data = await apiFetch<AuthSession>("/api/auth/me", {
      cache: "no-store",
    });
    setCsrfToken(data.csrf_token);
    return data;
  },

  async logout(): Promise<void> {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } finally {
      setCsrfToken(null);
    }
  },

  getLocations: () => apiFetch<AffectedLocation[]>("/api/locations"),
  createLocation: (body: {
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
    access_mode: "ROAD" | "4X4_ONLY" | "AIR_OR_BOAT";
  }) =>
    apiFetch<AffectedLocation>("/api/locations", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateLocation: (id: number, body: Partial<AffectedLocation>) =>
    apiFetch<AffectedLocation>(`/api/locations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  getDepots: () => apiFetch<Depot[]>("/api/depots"),
  adjustInventory: (itemId: number, delta: number, reason: string) =>
    apiFetch<InventoryItem>(`/api/inventory/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ delta, reason }),
    }),

  getCorridors: () => apiFetch<RoadCorridor[]>("/api/corridors"),
  updateCorridorStatus: (
    corridorId: number,
    status: "OPEN" | "DEGRADED" | "BLOCKED",
    notes: string
  ) =>
    apiFetch<RoadCorridor>(`/api/corridors/${corridorId}`, {
      method: "PATCH",
      body: JSON.stringify({ status, notes }),
    }),

  getDispatches: () => apiFetch<Dispatch[]>("/api/dispatches"),
  createDispatch: (body: {
    depot_id: number;
    location_id: number;
    vehicle_type: "TRUCK" | "CONVOY_4X4" | "HELICOPTER";
    items: Array<{ resource_type: string; quantity: number }>;
    rationale: string;
  }) =>
    apiFetch<Dispatch>("/api/dispatches", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  approveDispatch: (
    dispatchId: number,
    decision: "APPROVE" | "REJECT",
    notes: string
  ) =>
    apiFetch<Dispatch>(`/api/dispatches/${dispatchId}/approve`, {
      method: "POST",
      body: JSON.stringify({ decision, notes }),
    }),

  updateDeliveryStatus: (
    dispatchId: number,
    status: "IN_TRANSIT" | "DELAYED" | "DELIVERED" | "CANCELLED",
    checkpoint: string,
    notes: string
  ) =>
    apiFetch<Dispatch>(`/api/dispatches/${dispatchId}/status`, {
      method: "POST",
      body: JSON.stringify({ status, checkpoint, notes }),
    }),

  getSimulationRuns: () => apiFetch<AgentRun[]>("/api/simulation/runs"),
  getScenarios: () => apiFetch<ScenarioInfo[]>("/api/simulation/scenarios"),
  runSimulation: (body: {
    scenario_name: string;
    weather_severity_multiplier: number;
    max_dispatches: number;
    replace_pending_proposals: boolean;
  }) =>
    apiFetch<AgentRun>("/api/simulation/run", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  resetDemo: (scenarioId: ScenarioId = "cyclone_kaveri") =>
    apiFetch<AgentRun>("/api/simulation/reset-demo", {
      method: "POST",
      body: JSON.stringify({ scenario_id: scenarioId }),
    }),
  generateRunBriefing: (runId: number) =>
    apiFetch<AgentRun>(`/api/simulation/runs/${runId}/briefing`, {
      method: "POST",
    }),

  getAuditLogs: (params?: { action?: string; status?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.action) qs.set("action", params.action);
    if (params?.status) qs.set("status", params.status);
    if (params?.limit) qs.set("limit", String(params.limit));
    const q = qs.toString();
    return apiFetch<AuditLogEntry[]>(`/api/audit${q ? `?${q}` : ""}`);
  },
};
