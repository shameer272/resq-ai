# RESQ AI — Autonomous Disaster Response & Supply Chain Logistics Platform

> **SIMULATION NOTICE**: All incident telemetry, weather conditions, affected zones, road corridors, and depot inventories in RESQ AI's demonstration scenarios are **simulated data** clearly labelled across both API responses (`is_simulated: true`) and the UI.

## 1. Project Overview

RESQ AI is a full-stack, security-hardened emergency operations command center combining **deterministic multi-agent logistics intelligence** with **human-in-the-loop Commander authorization**, **server-enforced RBAC**, **Leaflet + OpenStreetMap** tactical visualization, and optional **Google Gemini** executive briefings.

- **Docs**:
  - [Architecture Documentation](docs/ARCHITECTURE.md)
  - [Implementation Plan & Execution Spec](docs/IMPLEMENTATION_PLAN.md)
  - [3-Minute Judge Demo Script](docs/JUDGE_DEMO_SCRIPT.md)

---

## 2. Problem Statement

During rapid-onset coastal cyclones and severe floods, emergency logistics teams face compounding operational failures:
- **Opaque triage**: Spreadsheets and static reports fail to explain why one ward is prioritized over another as flood depths, medical needs, and resupply delays evolve.
- **Unsafe or severed routing**: Standard relief trucks are routed onto washed-out bridges or deeply flooded roads without automated vehicle/weather safety gating.
- **Unverified AI & weak accountability**: Unconstrained LLM outputs risk hallucinating coordinates, routes, or stock levels, while lacking human sign-off, atomic stock reservation, and an immutable audit trail.

---

## 3. Solution

RESQ AI separates **deterministic mission-critical calculations** from **optional AI summarization**:
1. **Six Deterministic Agents** evaluate meteorological hazards, compute an explainable `0–100` severity score across 8 weighted factors, allocate depot inventory without over-committing stock, compute Dijkstra shortest risk-weighted paths avoiding `BLOCKED` corridors, and enforce rule-based vehicle safety gates (`PASS` / `CAUTION` / `BLOCKED`).
2. **Human-in-the-Loop Command**: Orchestrator proposals enter `PENDING_APPROVAL` and require an authenticated **Incident Commander** to approve (atomically moving depot stock from `available` to `reserved`) or reject before dispatch execution.
3. **Grounded Gemini Briefing (Optional)**: When `RESQ_GEMINI_API_KEY` is configured server-side, `GeminiBriefingService` sends strictly sanitized, non-PII simulated metrics to Google Gemini (`gemini-2.5-flash`) for Commander briefings—and transparently falls back to a deterministic local briefing when unconfigured or offline.

---

## 4. Key Features

- **Multi-Agent Orchestration Engine**: Runs `WeatherAgent` → `RiskPrioritisationAgent` → `SupplyAgent` → `RoutePlanningAgent` → `SafetyAgent` → `LogisticsAgent` with inspectable step-by-step JSON traces (`Agent Trace` tab).
- **Explainable Severity Scoring**: 8-factor weighted breakdown (`medical_urgency`, `affected_population_ratio`, `infrastructure_damage`, `weather_hazard`, `vulnerable_ratio`, `shelter_deficit`, `resupply_lag`, `demand_pressure`) updated dynamically on zone edits and completed deliveries.
- **Interactive Tactical Map**: Client-side Leaflet + OpenStreetMap display of severity-coded zones, operational depots, `OPEN` / `DEGRADED` / `BLOCKED` corridors, and ground/air dispatch polylines.
- **End-to-End Dispatch & Inventory Lifecycle**: Atomic stock reservation on Commander approval, `APPROVED` → `IN_TRANSIT` / `DELAYED` → `DELIVERED` / `CANCELLED` checkpoint tracking, stock release on cancellation, and automatic post-delivery demand reduction and severity recalculation.
- **Three Reproducible Simulated Scenarios**:
  1. `cyclone_kaveri` — *Cyclone Kaveri — Coastal Delta Flood Response*: Balanced multi-modal dispatch across `ROAD`, `4X4_ONLY`, and `AIR_OR_BOAT` zones with washed-out estuary bridges (`COR-BRIDGE-01`, `COR-RIV-ISL`).
  2. `blocked_bridge_flood` — *Blocked Bridge Flood Emergency*: Severed central links (`COR-CEN-COAST`, `COR-INL-CEN`) and offline `DEP-CENTRAL` helipad forcing northern detours and caution-flagged convoys.
  3. `remote_medical_shortage` — *Remote Village Medical Shortage*: Depleted central/northern medical stock vs. 755-kit surge demand, surfacing network deficits and prioritizing `DEP-AIR` airlift triage.
- **Enterprise-Grade Security & Accessibility**: PBKDF2-HMAC-SHA256 password hashing (`600,000` iterations), opaque HMAC-hashed server-side sessions in `HttpOnly` + `SameSite=Lax` cookies, `X-CSRF-Token` validation, 3-role RBAC (`commander`, `operator`, `observer`), sliding-window rate limiting (`15/min` login, `180/min` API), strict Pydantic `extra="forbid"` schemas, immutable `audit_logs`, and WCAG 2.0/2.1 A/AA compliance verified via `@axe-core/playwright`.

---

## 5. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js `16.5.1` (App Router, Turbopack), React `19.3.1`, TypeScript `5`, Tailwind CSS `4.3.3`, Leaflet `1.9.4` + OpenStreetMap, Lucide React `1.89.0` |
| **Backend** | Python `3.12`, FastAPI `0.115.6`, Uvicorn `0.34.0`, SQLAlchemy `2.0.36`, Pydantic `2.10.4` + `pydantic-settings 2.7.1`, `httpx 0.28.1` |
| **Database** | SQLite with foreign keys, WAL mode, and monotonic `AUTOINCREMENT` `agent_runs` IDs |
| **Optional LLM** | Google Gemini REST API (`gemini-2.5-flash` via server-side `x-goog-api-key`) with deterministic fallback |
| **Testing & QA** | `pytest 8.3.4`, Playwright `1.65.2`, `@axe-core/playwright 4.14.1`, ESLint `10` |

---

## 6. Architecture

RESQ AI uses a five-layer architecture ([`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)):
1. **User Interface (`frontend/src/`)**: Command Overview & Map, Dispatches & Tracking, Zones/Corridors/Inventory, Agent Trace & Grounded Briefing, and Audit History.
2. **Backend Security & REST Layer (`backend/app/main.py`, `security.py`, `routers/`)**: Auth, CSRF, RBAC, rate limiting, CORS, security headers, and strict request validation.
3. **Multi-Agent Intelligence (`backend/app/agents/`)**: Six stateless/deterministic domain agents.
4. **Orchestration & Briefing Services (`orchestrator.py`, `services/gemini_briefing.py`)**: Coordinates agent execution, persists traces/proposals, and generates sanitized Gemini or fallback briefings.
5. **SQLite Persistence (`models.py`, `seed.py`)**: Stores users, sessions, depots, inventory, affected locations, corridors, dispatches, delivery events, agent runs, and immutable audit logs.

---

## 7. Setup Instructions

### Prerequisites
- Python `3.12+`
- Node.js `20+` and `npm`

### First-Time Setup
1. **Backend environment**:
   ```powershell
   cd C:\RESQ-AI\backend
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements.txt
   Copy-Item .env.example .env
   ```
   Edit `backend\.env` to set a strong `RESQ_SECRET_KEY` (32+ characters) and optionally configure `RESQ_GEMINI_API_KEY` (server-side only; never place keys in `frontend/`).

2. **Frontend environment**:
   ```powershell
   cd C:\RESQ-AI\frontend
   npm install
   Copy-Item .env.example .env.local
   ```
   `frontend\.env.local` defaults to `NEXT_PUBLIC_API_URL=http://localhost:8000`.

### Run Locally
1. **Start Backend (FastAPI + SQLite)**:
   ```powershell
   cd C:\RESQ-AI\backend
   .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Start Frontend (Next.js)**:
   ```powershell
   cd C:\RESQ-AI\frontend
   npm run dev
   ```
3. Open `http://localhost:3000`.

---

## 8. Demo Instructions

### Seeded Demo RBAC Accounts

> **HACKATHON-ONLY CREDENTIALS WARNING**: These seeded demo accounts and quick-fill credentials are provided **solely for local hackathon judging and evaluation** and are **not suitable for production**. Remove or gate demo seeding and rotate `RESQ_SECRET_KEY` before deploying publicly.

| Role | Username | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Incident Commander** | `commander` | `ResqCommander!2026` | Full control + approve/reject dispatches + load/reset scenarios |
| **Logistics Operator** | `operator` | `ResqOperator!2026` | Run simulations, edit zones/corridors/stock, track deliveries (cannot approve dispatches or reset scenarios) |
| **Relief Observer** | `observer` | `ResqObserver!2026` | Read-only access to dashboard, map, agent traces, and audit history |

### Quick Judge Walkthrough (see [`docs/JUDGE_DEMO_SCRIPT.md`](docs/JUDGE_DEMO_SCRIPT.md) for the full 3-minute script)
1. **RBAC Enforcement**: Sign in as `operator`, open **Dispatches & Tracking**, and confirm **Approve & Reserve Stock** is disabled with a server-enforced notice. Sign out and sign in as `commander`.
2. **Multi-Agent Orchestration & Briefing**: Inspect the tactical map and **Explainable Severity Score Breakdown**, click **Run Agent Orchestration**, open **Agent Trace**, and click **Generate Grounded Briefing** (`Google Gemini` when configured, or `Deterministic Fallback`).
3. **Human Approval & Delivery Completion**: In **Dispatches & Tracking**, approve a pending dispatch (e.g., `HELICOPTER` to `LOC-DELTA`), transition it via **Mark In Transit** → **Confirm Delivered**, and observe the zone's demand and severity score drop on **Command Overview & Map**.
4. **Scenario Switching & Audit Trail**: Switch between `Blocked Bridge Flood Emergency` and `Remote Village Medical Shortage` using **Load / Reset Scenario**, then inspect **Audit History**.

---

## 9. Automated Verification & Screenshots

```powershell
# Backend unit, security, RBAC, and multi-scenario tests (12 tests)
cd C:\RESQ-AI\backend
.\.venv\Scripts\pytest.exe -v

# Frontend TypeScript, ESLint, production build, and Playwright + axe-core E2E
cd C:\RESQ-AI\frontend
npx tsc --noEmit
npm run lint
npm run build
npm run test:e2e
```

Playwright E2E screenshots saved in `docs/screenshots/`:
- `docs/screenshots/01-login.png` — Command Center Sign-In & Demo RBAC selector
- `docs/screenshots/02-overview-map.png` — Tactical Leaflet Map, KPIs, Severity Ranking & Breakdown
- `docs/screenshots/03-dispatches-approval.png` — Human Approval Queue & Delivery Tracking
- `docs/screenshots/04-zones-inventory.png` — Affected Zones, Transport Corridors & Depot Inventory
- `docs/screenshots/05-agent-trace-briefing.png` — 4-Step Multi-Agent Trace & Grounded Briefing

---

## 10. Hackathon Judging Criteria Evidence Matrix

| Criterion | Implementation Evidence & Observed Verification |
| :--- | :--- |
| **Code Quality** | Modular 5-layer codebase (`backend/app/agents/`, `routers/`, `services/`, `frontend/src/components/`); strict `StrictModel` (`extra="forbid"`), centralized serializers, monotonic SQLite `AUTOINCREMENT` `agent_runs` IDs with safe startup migration (`main.py`), `tsc --noEmit` (`0` errors), and `npm run lint` (`0` ESLint errors). |
| **Security** | PBKDF2-HMAC-SHA256 (`600,000` iterations), opaque HMAC-hashed server sessions in `HttpOnly` + `SameSite=Lax` cookies, `X-CSRF-Token` validation, 3-role server RBAC, sliding-window rate limits (`15/min` login, `180/min` API), restricted CORS, CSP/security headers, immutable `audit_logs`, PII-stripped Gemini payload, `.gitignore` exclusion of `.env` & `*.db*`, and `4/4` passing tests in `tests/test_security.py`. |
| **Efficiency** | Precomputed per-vehicle corridor adjacency lists (`LogisticsAgent`) for Dijkstra shortest risk-weighted routing (`RoutePlanningAgent`), single-pass greedy virtual stock pooling (`SupplyAgent`), SQLite WAL mode + `joinedload` queries, `20 ms` full 6-zone/9-corridor simulation runtime observed in `05-agent-trace-briefing.png`, clean Next.js 16 Turbopack build (`1796ms`), and `12s` Gemini timeout with deterministic fallback. |
| **Testing** | `12/12` backend `pytest -v` tests passing (`test_security.py`, `test_agents_and_workflow.py`, `test_unit_agents_and_gemini.py`), `tsc --noEmit`, `eslint`, `next build`, and `1/1` Playwright E2E test (`e2e/resq.spec.ts`, `35.1s`) covering all 3 roles, 3 scenarios, atomic stock reservation, delivery lifecycle, and live Gemini briefing. |
| **Accessibility** | `Skip to main content` link, `aria-live="polite"` status banner, WAI-ARIA `tablist`/`tab`/`tabpanel`, keyboard-focusable regions (`tabIndex={0}`), `focus-visible:ring-2` outlines, and **0 critical or serious WCAG 2.0/2.1 A/AA violations** verified by `@axe-core/playwright` across all workspace tabs and login. |
| **Alignment** | Implements all 5 architectural layers, 6 deterministic agents, 15-step workflow, 3 reproducible disaster scenarios, explicit `SIMULATED` labelling (`is_simulated: true`), and mandatory Commander human-in-the-loop approval documented in `docs/IMPLEMENTATION_PLAN.md` and `docs/ARCHITECTURE.md`. |
| **Google Services** | Server-side **Google Gemini API** integration (`gemini-2.5-flash` via `x-goog-api-key` in `backend/app/services/gemini_briefing.py`) behind RBAC (`POST /api/simulation/runs/{run_id}/briefing`), verified live (`source: "gemini"`, `fallback_reason: None`) directly and in Playwright E2E (`05-agent-trace-briefing.png`), with PII sanitization and `deterministic_fallback`. |
