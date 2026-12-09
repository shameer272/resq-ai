from typing import Any, Dict, List
from app.agents.weather import LocationWeatherAssessment
from app.models import AffectedLocation


WEIGHTS = {
    "affected_population_ratio": 18.0,
    "vulnerable_ratio": 10.0,
    "medical_urgency": 22.0,
    "infrastructure_damage": 12.0,
    "shelter_deficit": 10.0,
    "weather_hazard": 12.0,
    "resupply_lag": 8.0,
    "demand_pressure": 8.0,
}


def compute_location_severity(
    loc: AffectedLocation,
    weather_hazard_index: float,
) -> Dict[str, Any]:
    pop_total = max(1, loc.population_total)
    pop_affected = max(0, min(loc.population_affected, pop_total))

    affected_ratio = min(1.0, pop_affected / pop_total)
    vulnerable_ratio = min(1.0, loc.vulnerable_count / max(1, pop_affected)) if pop_affected > 0 else 0.0
    medical_idx = max(0.0, min(1.0, loc.medical_urgency_index))
    infra_idx = max(0.0, min(1.0, loc.infrastructure_damage_index))
    shelter_idx = max(0.0, min(1.0, loc.shelter_deficit_ratio))
    weather_idx = max(0.0, min(1.0, weather_hazard_index))
    resupply_lag_idx = min(1.0, max(0.0, loc.hours_since_resupply) / 48.0)

    demand_pressure_idx = min(
        1.0,
        (
            min(1.0, loc.demand_water_liters / 6000.0)
            + min(1.0, loc.demand_food_rations / 2500.0)
            + min(1.0, loc.demand_medical_kits / 150.0)
            + min(1.0, loc.demand_shelter_kits / 250.0)
            + min(1.0, loc.demand_fuel_liters / 1200.0)
        )
        / 5.0,
    )

    factors = {
        "affected_population_ratio": round(affected_ratio, 4),
        "vulnerable_ratio": round(vulnerable_ratio, 4),
        "medical_urgency": round(medical_idx, 4),
        "infrastructure_damage": round(infra_idx, 4),
        "shelter_deficit": round(shelter_idx, 4),
        "weather_hazard": round(weather_idx, 4),
        "resupply_lag": round(resupply_lag_idx, 4),
        "demand_pressure": round(demand_pressure_idx, 4),
    }

    contributions = {
        key: round(factors[key] * WEIGHTS[key], 2)
        for key in WEIGHTS
    }

    raw_score = sum(contributions.values())
    if loc.status == "RESUPPLIED" and demand_pressure_idx == 0.0:
        raw_score = min(raw_score, 25.0)

    score = round(max(0.0, min(100.0, raw_score)), 2)

    if score >= 75.0:
        tier = "CRITICAL"
    elif score >= 55.0:
        tier = "HIGH"
    elif score >= 35.0:
        tier = "MODERATE"
    else:
        tier = "LOW"

    return {
        "score": score,
        "tier": tier,
        "breakdown": {
            "weights": WEIGHTS,
            "factors": factors,
            "contributions": contributions,
            "total_score": score,
            "tier": tier,
        },
    }


class RiskPrioritisationAgent:
    """Ranks affected locations using deterministic multi-factor severity scoring."""

    name = "RiskPrioritisationAgent"

    def evaluate(
        self,
        locations: List[AffectedLocation],
        weather_assessments: Dict[str, LocationWeatherAssessment],
    ) -> Dict[str, Any]:
        ranked: List[Dict[str, Any]] = []

        for loc in locations:
            w = weather_assessments[loc.code]
            result = compute_location_severity(loc, w.weather_hazard_index)
            ranked.append(
                {
                    "location": loc,
                    "score": result["score"],
                    "tier": result["tier"],
                    "breakdown": result["breakdown"],
                }
            )

        ranked.sort(key=lambda item: (-item["score"], -item["location"].demand_medical_kits, item["location"].code))

        return {
            "agent": self.name,
            "ranked_locations": ranked,
            "trace": {
                "weights": WEIGHTS,
                "tier_thresholds": {"CRITICAL": ">=75", "HIGH": ">=55", "MODERATE": ">=35", "LOW": "<35"},
                "ranking": [
                    {
                        "rank": idx + 1,
                        "location_code": item["location"].code,
                        "location_name": item["location"].name,
                        "severity_score": item["score"],
                        "severity_tier": item["tier"],
                        "top_drivers": sorted(
                            item["breakdown"]["contributions"].items(),
                            key=lambda kv: kv[1],
                            reverse=True,
                        )[:3],
                    }
                    for idx, item in enumerate(ranked)
                ],
            },
        }
