import json
from typing import List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.agents.orchestrator import OrchestrationService
from app.audit import record_audit
from app.database import get_db
from app.models import AgentRun, User
from app.scenarios import SCENARIO_CATALOG
from app.schemas import (
    AgentRunOut,
    ScenarioInfoOut,
    ScenarioResetRequest,
    SimulationRunRequest,
)
from app.security import get_client_ip, get_current_user, require_roles
from app.seed import reset_demo_scenario
from app.services.gemini_briefing import GeminiBriefingService

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


def serialize_agent_run(run: AgentRun) -> AgentRunOut:
    try:
        trace = json.loads(run.trace_json or "{}")
    except json.JSONDecodeError:
        trace = {}
    briefing = None
    if run.briefing_json:
        try:
            briefing = json.loads(run.briefing_json)
        except json.JSONDecodeError:
            briefing = None
    return AgentRunOut(
        id=run.id,
        scenario_name=run.scenario_name,
        triggered_by_username=run.triggered_by_username,
        status=run.status,
        locations_evaluated=run.locations_evaluated,
        dispatches_proposed=run.dispatches_proposed,
        summary=run.summary,
        trace=trace,
        briefing=briefing,
        duration_ms=run.duration_ms,
        is_simulated=run.is_simulated,
        created_at=run.created_at,
    )


@router.get("/runs", response_model=List[AgentRunOut])
def list_simulation_runs(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    runs = db.query(AgentRun).order_by(AgentRun.id.desc()).limit(20).all()
    return [serialize_agent_run(r) for r in runs]


@router.post("/run", response_model=AgentRunOut)
def run_simulation(
    payload: SimulationRunRequest,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    run = OrchestrationService().run_simulation(
        db,
        user=user,
        scenario_name=payload.scenario_name,
        weather_severity_multiplier=payload.weather_severity_multiplier,
        max_dispatches=payload.max_dispatches,
        replace_pending_proposals=payload.replace_pending_proposals,
        ip_address=get_client_ip(request),
    )
    return serialize_agent_run(run)


@router.post("/runs/{run_id}/briefing", response_model=AgentRunOut)
def generate_run_briefing(
    run_id: int,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Simulation run not found")

    try:
        trace = json.loads(run.trace_json or "{}")
    except json.JSONDecodeError:
        trace = {}

    briefing = GeminiBriefingService().generate(
        trace=trace,
        scenario_name=run.scenario_name,
        summary=run.summary,
    )
    run.briefing_json = json.dumps(briefing)

    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="AI_BRIEFING_GENERATED",
        resource_type="agent_run",
        resource_id=str(run.id),
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={"source": briefing.get("source"), "model": briefing.get("model")},
    )
    db.commit()
    db.refresh(run)
    return serialize_agent_run(run)


@router.get("/scenarios", response_model=List[ScenarioInfoOut])
def list_scenarios(_user: User = Depends(get_current_user)):
    return [ScenarioInfoOut(**s) for s in SCENARIO_CATALOG]


@router.post("/reset-demo", response_model=AgentRunOut)
def reset_demo(
    request: Request,
    payload: Optional[ScenarioResetRequest] = Body(default=None),
    user: User = Depends(require_roles(["commander"])),
    db: Session = Depends(get_db),
):
    scenario_id = payload.scenario_id if payload else "cyclone_kaveri"
    run = reset_demo_scenario(
        db,
        actor=user,
        scenario_id=scenario_id,
        ip_address=get_client_ip(request),
    )
    return serialize_agent_run(run)
