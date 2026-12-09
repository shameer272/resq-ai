import json
import secrets
import time
from typing import Any, Dict, List

from sqlalchemy.orm import Session, joinedload

from app.agents.logistics import LogisticsAgent
from app.agents.risk import RiskPrioritisationAgent
from app.agents.routing import RoutePlanningAgent
from app.agents.safety import SafetyAgent
from app.agents.supply import SupplyAgent
from app.agents.weather import WeatherAgent
from app.audit import record_audit
from app.models import (
    AffectedLocation,
    AgentRun,
    Depot,
    Dispatch,
    DispatchItem,
    RoadCorridor,
    User,
)


class OrchestrationService:
    """Coordinates Weather, Risk, Supply, Route, Safety, and Logistics agents deterministically."""

    def __init__(self) -> None:
        self.weather_agent = WeatherAgent()
        self.risk_agent = RiskPrioritisationAgent()
        self.route_agent = RoutePlanningAgent()
        self.supply_agent = SupplyAgent()
        self.safety_agent = SafetyAgent()
        self.logistics_agent = LogisticsAgent(
            route_agent=self.route_agent,
            supply_agent=self.supply_agent,
            safety_agent=self.safety_agent,
        )

    def run_simulation(
        self,
        db: Session,
        *,
        user: User,
        scenario_name: str,
        weather_severity_multiplier: float = 1.0,
        max_dispatches: int = 5,
        replace_pending_proposals: bool = True,
        ip_address: str | None = None,
    ) -> AgentRun:
        t0 = time.perf_counter()

        locations: List[AffectedLocation] = db.query(AffectedLocation).order_by(AffectedLocation.code).all()
        depots: List[Depot] = (
            db.query(Depot)
            .options(joinedload(Depot.inventory_items))
            .order_by(Depot.code)
            .all()
        )
        corridors: List[RoadCorridor] = db.query(RoadCorridor).order_by(RoadCorridor.code).all()

        # 1. Weather evaluation
        weather_res = self.weather_agent.evaluate(locations, corridors, multiplier=weather_severity_multiplier)

        # 2. Risk prioritisation & persist updated deterministic severity scores
        risk_res = self.risk_agent.evaluate(locations, weather_res["assessments"])
        for item in risk_res["ranked_locations"]:
            loc: AffectedLocation = item["location"]
            loc.severity_score = item["score"]
            loc.severity_tier = item["tier"]
            loc.severity_breakdown_json = json.dumps(item["breakdown"])

        # 3. Optionally clear stale unapproved orchestrator proposals before generating fresh ones
        replaced_count = 0
        if replace_pending_proposals:
            stale = (
                db.query(Dispatch)
                .filter(Dispatch.status == "PENDING_APPROVAL", Dispatch.proposed_by == "orchestrator")
                .all()
            )
            replaced_count = len(stale)
            for s in stale:
                db.delete(s)
            db.flush()

        # 4. Logistics orchestration (RoutePlanning + Supply + Safety)
        logistics_res = self.logistics_agent.plan_dispatches(
            ranked_locations=risk_res["ranked_locations"],
            depots=depots,
            corridors=corridors,
            weather_assessments=weather_res["assessments"],
            max_dispatches=max_dispatches,
        )

        # 5. Supply intelligence gap & remaining shortages summary
        supply_trace = self.supply_agent.summarize_supply_gap(
            locations=locations,
            depots=depots,
            proposals=logistics_res["proposals"],
        )

        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))

        trace_payload: Dict[str, Any] = {
            "is_simulated": True,
            "scenario_name": scenario_name,
            "weather_severity_multiplier": weather_severity_multiplier,
            "replaced_pending_proposals": replaced_count,
            "agents": [
                {"step": 1, "agent": "WeatherAgent", "output": weather_res["trace"]},
                {"step": 2, "agent": "RiskPrioritisationAgent", "output": risk_res["trace"]},
                {"step": 3, "agent": "SupplyAgent", "output": supply_trace},
                {"step": 4, "agent": "RoutePlanningAgent + SafetyAgent + LogisticsAgent", "output": logistics_res["trace"]},
            ],
        }

        proposals = logistics_res["proposals"]
        summary = (
            f"Evaluated {len(locations)} simulated zones across {len(corridors)} corridors; "
            f"generated {len(proposals)} pending dispatch proposal(s) in {duration_ms} ms."
        )

        agent_run = AgentRun(
            scenario_name=scenario_name,
            triggered_by_user_id=user.id,
            triggered_by_username=user.username,
            status="COMPLETED",
            locations_evaluated=len(locations),
            dispatches_proposed=len(proposals),
            summary=summary,
            trace_json=json.dumps(trace_payload),
            duration_ms=duration_ms,
            is_simulated=True,
        )
        db.add(agent_run)
        db.flush()

        for p in proposals:
            code = f"DSP-{agent_run.id:03d}-{p['priority_rank']:02d}-{secrets.token_hex(2).upper()}"
            dispatch = Dispatch(
                dispatch_code=code,
                agent_run_id=agent_run.id,
                depot_id=p["depot"].id,
                location_id=p["location"].id,
                vehicle_type=p["vehicle_type"],
                priority_rank=p["priority_rank"],
                severity_score_at_plan=p["severity_score"],
                status="PENDING_APPROVAL",
                safety_status=p["safety"].status,
                safety_notes=p["safety"].notes,
                route_summary=p["route"].route_summary,
                route_coords_json=json.dumps(p["route"].route_coords),
                corridor_codes_json=json.dumps(p["route"].corridor_codes),
                distance_km=p["route"].distance_km,
                estimated_hours=p["route"].estimated_hours,
                route_risk_score=p["route"].route_risk_score,
                rationale=p["rationale"],
                proposed_by="orchestrator",
                is_simulated=True,
            )
            db.add(dispatch)
            db.flush()
            for item in p["allocation"]:
                db.add(
                    DispatchItem(
                        dispatch_id=dispatch.id,
                        resource_type=item["resource_type"],
                        unit=item["unit"],
                        quantity=item["quantity"],
                    )
                )

        record_audit(
            db,
            actor_user_id=user.id,
            actor_username=user.username,
            actor_role=user.role,
            action="SIMULATION_RUN",
            resource_type="agent_run",
            resource_id=str(agent_run.id),
            status="SUCCESS",
            ip_address=ip_address,
            details={
                "scenario_name": scenario_name,
                "weather_multiplier": weather_severity_multiplier,
                "locations_evaluated": len(locations),
                "dispatches_proposed": len(proposals),
                "replaced_pending_proposals": replaced_count,
            },
        )
        db.commit()
        db.refresh(agent_run)
        return agent_run
