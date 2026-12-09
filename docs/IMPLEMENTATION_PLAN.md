# RESQ AI
## Implementation Plan & Technical Execution Document

**Project:** RESQ AI – Autonomous Disaster Response & Supply Chain Logistics Swarm  
**Category:** Artificial Intelligence / Multi-Agent Systems / Disaster Management  
**Frontend:** Next.js + TypeScript  
**Backend:** Python FastAPI  
**Database:** SQLite  
**Mapping:** Leaflet + OpenStreetMap

---

## 1. Project Objective

RESQ AI is an AI-powered disaster response and supply chain coordination platform designed to improve the speed, efficiency and reliability of emergency relief operations.

The platform uses specialised AI agents to analyse disaster conditions, assess affected locations, identify resource shortages, prioritise emergency requirements, calculate delivery routes and coordinate relief operations.

Its primary objective is to ensure that essential supplies such as food, drinking water, medicines and shelter materials reach affected communities through a coordinated, explainable and human-supervised decision-making process.

## 2. System Architecture

The application consists of five major layers.

### Layer 1: User Interface
- Emergency Command Center
- Tactical Disaster Map
- Resource Management
- Dispatch Management
- AI Agent Monitoring
- Audit and Security Monitoring

### Layer 2: Backend API
- FastAPI application
- Authentication and session management
- Role-based access control
- Request validation
- Operational APIs
- Audit logging

### Layer 3: Multi-Agent Intelligence
- Weather Intelligence Agent
- Emergency Risk Prioritisation Agent
- Supply Intelligence Agent
- Route Planning Agent
- Safety Evaluation Agent
- Logistics Coordination Agent

### Layer 4: Orchestration Engine
- Coordinates specialised agents.
- Collects agent outputs.
- Evaluates emergency priorities.
- Generates relief recommendations.
- Creates dispatch proposals.
- Records agent execution traces (and optional server-side Google Gemini / deterministic fallback briefings via `POST /api/simulation/runs/{run_id}/briefing`).

### Layer 5: Database
- Users
- Sessions
- Disaster locations
- Depots
- Inventory
- Corridors
- Dispatches
- Agent runs
- Audit logs

## 3. Multi-Agent Implementation

### Weather Intelligence Agent
Analyses wind, rainfall, flood depth and visibility.

Output:
- Hazard index
- Weather restrictions
- Vehicle and transport restrictions

### Risk Prioritisation Agent
Calculates an explainable emergency severity score from 0–100.

Output:
- Emergency severity
- Priority classification
- Factor-by-factor score breakdown

### Supply Intelligence Agent
Evaluates available inventory against emergency demand.

Output:
- Required supplies
- Available supplies
- Resource allocation
- Remaining shortages

### Route Planning Agent
Uses graph-based Dijkstra pathfinding to identify available delivery corridors.

Output:
- Recommended route
- Transport type
- Estimated route distance
- Blocked corridor avoidance

### Safety Agent
Evaluates whether a proposed delivery is safe.

Output:
- PASS
- CAUTION
- BLOCKED

### Logistics Coordination Agent
Coordinates the outputs of the specialised agents and creates dispatch proposals.

Output:
- Proposed delivery
- Assigned resources
- Route information
- Pending human approval

## 4. End-to-End Operational Workflow

1. An emergency scenario is created or activated.
2. Affected locations and disaster conditions are loaded.
3. Weather Intelligence Agent analyses environmental conditions.
4. Risk Agent calculates emergency severity.
5. Supply Agent identifies resource availability.
6. Route Agent calculates delivery routes.
7. Safety Agent evaluates delivery feasibility.
8. Logistics Agent generates dispatch proposals.
9. Authorised Commander reviews the recommendations.
10. Commander approves or rejects dispatches.
11. Inventory is reserved upon approval.
12. Delivery progress is updated.
13. Completed deliveries reduce outstanding demand.
14. Emergency severity is recalculated.
15. Audit records preserve the operational history.

## 5. Security Implementation

- Password hashing using PBKDF2-HMAC-SHA256.
- Secure random session tokens.
- Hashed session storage.
- Session expiration and revocation.
- HttpOnly and SameSite cookies.
- CSRF protection.
- Role-based access control.
- Strict request validation.
- Rate limiting.
- Restricted CORS.
- Environment-based secrets.
- Immutable audit records.
- Server-side permission checks.

### User Roles

**Commander**
- Full operational access.
- Review dispatch proposals.
- Approve or reject dispatches.
- Access security and audit records.

**Operator**
- Run disaster simulations.
- Manage inventory and locations.
- Manage corridors.
- Update delivery tracking.
- Cannot approve dispatches or load/reset scenarios.

**Observer**
- Read-only operational dashboard.
- View disaster maps.
- View agent execution traces.
- View audit records.

## 6. Hackathon Demonstration Scenarios

**Primary Scenario: Simulated Cyclone Kaveri** (plus **Blocked Bridge Flood Emergency** and **Remote Village Medical Shortage**)

1. Activate the simulated cyclone emergency.
2. Display affected locations on the tactical map.
3. Run all specialised agents.
4. Show emergency severity calculations.
5. Identify shortages of food, water and medical supplies.
6. Generate recommended relief routes.
7. Identify unsafe or blocked corridors.
8. Generate dispatch proposals.
9. Log in as Commander and approve a dispatch.
10. Track delivery progress.
11. Complete the delivery.
12. Show updated inventory, demand and emergency severity.
