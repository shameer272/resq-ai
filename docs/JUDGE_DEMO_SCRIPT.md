# RESQ AI — 3-Minute Judge Demonstration Script

> **Pre-Demo Setup:** Start the backend (`.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000` in `backend/`) and frontend (`npm run dev` in `frontend/`), then open `http://localhost:3000`. All telemetry is clearly labelled **SIMULATED**.

---

### Minute 0:00 – 0:45 | RBAC & Security Gate (Operator vs Commander)
1. On the **Operator Sign In** screen, click the **Logistics Operator** demo card (`operator`) and sign in.
2. Open **Dispatches & Tracking**: point out the server-enforced notice and disabled **Approve & Reserve Stock** button—Operators can run simulations and track convoys, but cannot self-approve dispatches.
3. Click **Sign Out**, then click **Incident Commander** (`commander`) and sign in.

### Minute 0:45 – 1:45 | Multi-Agent Orchestration & Explainable Intelligence
1. On **Command Overview & Map**, point out the Leaflet tactical map: severity-coded zones (critical/high/moderate/low), blue supply depots, dashed red blocked bridges (`COR-BRIDGE-01`, `COR-RIV-ISL`), and active route polylines.
2. Click any zone in **Severity Ranking** (e.g., `LOC-DELTA — Killai Estuarine Ward`) to show the **Explainable Severity Score Breakdown** (8 weighted factors summing to `/ 100`).
3. Click **Run Agent Orchestration** to execute all 6 deterministic agents.
4. Open **Agent Trace**, expand **Step 3: SupplyAgent** (`required_supplies`, `available_supplies`, `remaining_shortages_after_wave`), and click **Generate Grounded Briefing** to show the evidence-grounded summary (`deterministic_fallback` when offline/unconfigured, or Google Gemini API when `RESQ_GEMINI_API_KEY` is set).

### Minute 1:45 – 2:30 | Human Approval, Delivery Completion & Severity Drop
1. Open **Dispatches & Tracking** → **Pending Approval**: highlight how `LOC-DELTA` (`AIR_OR_BOAT`) is safely routed via `HELICOPTER` bypassing blocked bridges.
2. Click **Approve & Reserve Stock** on a pending dispatch → stock moves atomically from `available` to `reserved`.
3. Filter **Active Tracking**, click **Mark In Transit**, then **Confirm Delivered** → check the **Delivery Checkpoint Log** and return to **Overview** to show the delivered zone's demand and severity score dropping automatically.

### Minute 2:30 – 3:00 | Scenario Switching & Immutable Audit Trail
1. On **Command Overview & Map**, select **Blocked Bridge Flood Emergency** or **Remote Village Medical Shortage** from the scenario selector and click **Load / Reset Scenario** to demonstrate distinct routes, safety cautions, and medical shortages.
2. Open **Audit History** and filter by `DENIED` or `DISPATCH` to show the immutable trail of logins, RBAC denials, inventory edits, approvals, and deliveries.
