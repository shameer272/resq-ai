# RESQ AI — Architecture Documentation

## 1. System Overview

RESQ AI is a five-layer autonomous disaster response and supply chain coordination platform. All emergency scoring, supply allocation, route selection, safety checks, and human dispatch approvals execute deterministically on the FastAPI backend and persist to SQLite.

```mermaid
flowchart LR
    UI["Next.js + TypeScript UI\n(Leaflet Map, Approval Queue, Trace, Audit)"]
    API["FastAPI Security & REST Layer\n(Session Cookies, CSRF, RBAC, Rate Limit, Pydantic)"]
    ORCH["OrchestrationService\n(Deterministic Multi-Agent Pipeline)"]
    AGENTS["6 Specialized Agents\nWeather | Risk | Supply | Routing | Safety | Logistics"]
    GEMINI["Optional Google Gemini API\n(Sanitized Non-PII Briefing + Local Fallback)"]
    DB["SQLite Database\n(Users, Sessions, Locations, Depots, Dispatches, Audit)"]

    UI <-->|"HTTPS / JSON + Cookies + X-CSRF-Token"| API
    API --> ORCH
    ORCH --> AGENTS
    API -->|"Sanitized Trace Only (No PII)"| GEMINI
    API <--> DB
    ORCH <--> DB
```

---

## 2. Backend Layers (`backend/app/`)

### API & Security Middleware
- **`main.py`**: Configures restricted CORS (`RESQ_ALLOWED_ORIGINS`), sliding-window rate limiting (`15/min` on `/api/auth/login`, `180/min` on `/api/*`), security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Content-Security-Policy`), and startup schema initialization, `agent_runs` `AUTOINCREMENT` migration, and seeding.
- **`security.py`**:
  - Password hashing via PBKDF2-HMAC-SHA256 (`600,000` iterations, 16-byte random salt, `hmac.compare_digest`).
  - Server-side opaque sessions (`user_sessions` storing SHA-256 HMAC token hashes, `HttpOnly` + `SameSite=Lax` cookie `resq_session`, expiration, and logout revocation).
  - Double-validation CSRF check (`X-CSRF-Token` matched against session `csrf_token`) on all authenticated `POST`, `PUT`, `PATCH`, `DELETE` requests.
  - Role-based access control (`commander`, `operator`, `observer`) logging denied attempts to `audit_logs` (`AUTHORIZATION_DENIED`).

### Multi-Agent Engine (`backend/app/agents/`)
1. **`WeatherAgent`** (`weather.py`): Computes deterministic hazard index `[0.0, 1.0]` from wind, rainfall, flood depth, and visibility (`0.25*wind + 0.25*rain + 0.35*flood + 0.15*visibility`), flagging flight restrictions (`wind > 95 km/h` or `visibility < 0.8 km`).
2. **`RiskPrioritisationAgent`** (`risk.py`): Computes an explainable `0–100` Emergency Severity Score across 8 weighted factors: affected population (`18`), vulnerable ratio (`10`), medical urgency (`22`), infrastructure damage (`12`), shelter deficit (`10`), weather hazard (`12`), resupply lag (`8`), and demand pressure (`8`).
3. **`SupplyAgent`** (`supply.py`): Allocates available depot stock in priority order (`medical_kits`, `water_liters`, `food_rations`, `shelter_kits`, `fuel_liters`) without over-committing inventory, and computes `required_supplies`, `available_supplies`, `allocated_in_proposals`, and `remaining_shortages_after_wave`.
4. **`RoutePlanningAgent`** (`routing.py`): Precomputes vehicle-specific corridor adjacency lists and runs Dijkstra pathfinding minimizing risk-weighted travel hours while avoiding `BLOCKED` corridors.
5. **`SafetyAgent`** (`safety.py`): Deterministic safety gate (`PASS`, `CAUTION`, `BLOCKED`) enforcing `AIR_OR_BOAT` → helicopter-only, `4X4_ONLY` → blocks standard trucks, flood wading limits (`>= 1.1m` blocks trucks), and helicopter wind/visibility ceilings.
6. **`LogisticsAgent` & `OrchestrationService`** (`logistics.py`, `orchestrator.py`): Evaluates `(depot, vehicle)` pairs, selects lowest objective cost passing safety, records `AgentRun` JSON traces (with monotonic SQLite `AUTOINCREMENT` IDs preserved across scenario resets), updates location severity scores, and creates `PENDING_APPROVAL` `Dispatch` records.

### Optional Gemini Briefing (`backend/app/services/gemini_briefing.py`)
- Reads `RESQ_GEMINI_API_KEY` (or `GEMINI_API_KEY`) strictly on the backend and passes it via `x-goog-api-key` header.
- `_sanitize_run_payload` strips all user/session/PII fields, sending only simulated zone codes, corridor statuses, and shortage totals.
- Falls back transparently to `deterministic_fallback` if no key is configured, the API returns non-200, or the 12s HTTP request times out.

---

## 3. Reproducible Simulated Scenarios (`backend/app/scenarios.py`)

| Scenario ID | Focus | Key Differences |
| :--- | :--- | :--- |
| `cyclone_kaveri` | Balanced coastal flood response | 6 coastal/inland zones, 2 blocked estuary bridges (`COR-BRIDGE-01`, `COR-RIV-ISL`), 1 initial `IN_TRANSIT` convoy (`DSP-000-ACTIVE`). |
| `blocked_bridge_flood` | Multi-corridor cutoff & detours | Severed central road/bridge links (`COR-CEN-COAST`, `COR-INL-CEN` blocked), Central Hub helipad offline, elevated flood depth forcing `DEP-AIR`/`DEP-NORTH` detours and `CAUTION` flags. |
| `remote_medical_shortage` | Scarcity & medical airlift | Depleted medical kits at `DEP-CENTRAL` (`20`) and `DEP-NORTH` (`35`) vs surge demand (`755` kits total), surfacing `network_stock_deficits` and `DEP-AIR` triage lifts. |

---

## 4. Frontend Architecture (`frontend/src/`)

- **`OperationsWorkspace.tsx`**: Accessible command center shell (`Skip to main content`, `aria-live="polite"`, WAI-ARIA `tablist`/`tab`/`tabpanel`, scenario switcher, orchestrator controls).
- **`TacticalMap.tsx`**: Client-only Leaflet + OpenStreetMap map (`role="region"`) rendering severity-coded zones, depots, corridor statuses, and dispatch polylines.
- **`DispatchesTab.tsx`**: Human approval queue (`commander`-only `Approve & Reserve Stock` / `Reject`), delivery tracking (`IN_TRANSIT` / `DELAYED` / `DELIVERED` / `CANCELLED`), and manual dispatch creation.
- **`ZonesInventoryTab.tsx`**: Add/edit affected zones (recalculating severity), toggle corridor statuses, and adjust depot inventory (`+500` / `-100`).
- **`AgentTraceAndAuditTabs.tsx`**: Inspectable step-by-step agent JSON traces, grounded briefing panel, and filterable audit history.
