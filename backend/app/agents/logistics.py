from typing import Any, Dict, List, Optional
from app.agents.routing import RoutePlanningAgent
from app.agents.safety import SafetyAgent
from app.agents.supply import SupplyAgent
from app.agents.weather import LocationWeatherAssessment
from app.models import AffectedLocation, Depot, RoadCorridor


class LogisticsAgent:
    """Selects optimal depot, vehicle, route, and payload per prioritized location."""

    name = "LogisticsAgent"

    def __init__(
        self,
        route_agent: RoutePlanningAgent,
        supply_agent: SupplyAgent,
        safety_agent: SafetyAgent,
    ) -> None:
        self.route_agent = route_agent
        self.supply_agent = supply_agent
        self.safety_agent = safety_agent

    def plan_dispatches(
        self,
        ranked_locations: List[Dict[str, Any]],
        depots: List[Depot],
        corridors: List[RoadCorridor],
        weather_assessments: Dict[str, LocationWeatherAssessment],
        max_dispatches: int = 5,
    ) -> Dict[str, Any]:
        virtual_pool = self.supply_agent.build_virtual_pool(depots)
        node_coords: Dict[str, tuple[float, float]] = {
            d.code: (d.latitude, d.longitude) for d in depots
        }
        for item in ranked_locations:
            loc: AffectedLocation = item["location"]
            node_coords[loc.code] = (loc.latitude, loc.longitude)

        proposals: List[Dict[str, Any]] = []
        skipped_locations: List[Dict[str, str]] = []
        adj_by_vehicle = {
            v: self.route_agent.build_adjacency(corridors, v)
            for v in ("TRUCK", "CONVOY_4X4")
        }

        for rank_idx, item in enumerate(ranked_locations, start=1):
            if len(proposals) >= max_dispatches:
                break

            loc: AffectedLocation = item["location"]
            total_demand = (
                loc.demand_water_liters
                + loc.demand_food_rations
                + loc.demand_medical_kits
                + loc.demand_shelter_kits
                + loc.demand_fuel_liters
            )
            if total_demand <= 0 or loc.status == "RESUPPLIED":
                skipped_locations.append(
                    {"location_code": loc.code, "reason": "No unmet resource demand remaining"}
                )
                continue

            weather = weather_assessments[loc.code]
            candidates: List[Dict[str, Any]] = []

            for depot in depots:
                for vehicle_type in ("TRUCK", "CONVOY_4X4", "HELICOPTER"):
                    route = self.route_agent.find_best_route(
                        depot=depot,
                        location=loc,
                        corridors=corridors,
                        node_coords=node_coords,
                        weather=weather,
                        vehicle_type=vehicle_type,
                        precomputed_adj=adj_by_vehicle.get(vehicle_type),
                    )
                    safety = self.safety_agent.evaluate(loc, route, weather, vehicle_type)
                    if safety.status == "BLOCKED":
                        continue

                    allocation = self.supply_agent.compute_allocation(
                        depot=depot,
                        location=loc,
                        vehicle_type=vehicle_type,
                        virtual_pool=virtual_pool,
                    )
                    if not allocation:
                        continue

                    total_units = sum(int(a["quantity"]) for a in allocation)
                    med_bonus = sum(int(a["quantity"]) * 25 for a in allocation if a["resource_type"] == "medical_kits")
                    safety_penalty = 0.0 if safety.status == "PASS" else 2.0
                    # Lower objective score is better: fast ETA, low risk, high payload coverage
                    objective = route.estimated_hours * 4.0 + route.route_risk_score * 0.15 + safety_penalty - (med_bonus * 0.005 + total_units * 0.001)

                    candidates.append(
                        {
                            "objective": objective,
                            "depot": depot,
                            "vehicle_type": vehicle_type,
                            "route": route,
                            "safety": safety,
                            "allocation": allocation,
                        }
                    )

            if not candidates:
                skipped_locations.append(
                    {
                        "location_code": loc.code,
                        "reason": "No safe route + available depot inventory combination found",
                    }
                )
                continue

            candidates.sort(key=lambda c: c["objective"])
            best = candidates[0]
            self.supply_agent.commit_virtual_allocation(best["depot"].id, best["allocation"], virtual_pool)

            allocation_text = ", ".join(f"{a['quantity']} {a['unit']} {a['resource_type']}" for a in best["allocation"])
            rationale = (
                f"Rank #{rank_idx} severity ({item['score']}/100, {item['tier']}). "
                f"Selected {best['depot'].code} via {best['vehicle_type']} "
                f"({best['route'].distance_km} km, ~{best['route'].estimated_hours}h, risk {best['route'].route_risk_score}/100). "
                f"Payload: {allocation_text}."
            )

            proposals.append(
                {
                    "priority_rank": len(proposals) + 1,
                    "severity_score": item["score"],
                    "depot": best["depot"],
                    "location": loc,
                    "vehicle_type": best["vehicle_type"],
                    "route": best["route"],
                    "safety": best["safety"],
                    "allocation": best["allocation"],
                    "rationale": rationale,
                }
            )

        return {
            "agent": self.name,
            "proposals": proposals,
            "skipped_locations": skipped_locations,
            "trace": {
                "proposals_generated": len(proposals),
                "skipped_locations": skipped_locations,
                "proposal_summaries": [
                    {
                        "priority_rank": p["priority_rank"],
                        "depot": p["depot"].code,
                        "location": p["location"].code,
                        "vehicle_type": p["vehicle_type"],
                        "safety_status": p["safety"].status,
                        "distance_km": p["route"].distance_km,
                        "estimated_hours": p["route"].estimated_hours,
                        "items": p["allocation"],
                    }
                    for p in proposals
                ],
            },
        }
