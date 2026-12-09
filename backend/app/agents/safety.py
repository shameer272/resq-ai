from dataclasses import dataclass
from typing import List
from app.agents.routing import RouteOption
from app.agents.weather import LocationWeatherAssessment
from app.models import AffectedLocation


@dataclass
class SafetyAssessment:
    status: str  # PASS | CAUTION | BLOCKED
    notes: str
    rules_triggered: List[str]


class SafetyAgent:
    """Applies deterministic operational safety rules before dispatch proposals are surfaced."""

    name = "SafetyAgent"

    def evaluate(
        self,
        location: AffectedLocation,
        route: RouteOption,
        weather: LocationWeatherAssessment,
        vehicle_type: str,
    ) -> SafetyAssessment:
        triggered: List[str] = []
        notes: List[str] = []
        status = "PASS"

        if not route.feasible:
            return SafetyAssessment(
                status="BLOCKED",
                notes=route.rejection_reason or "No feasible route available.",
                rules_triggered=["S0_NO_FEASIBLE_ROUTE"],
            )

        if location.access_mode == "AIR_OR_BOAT" and vehicle_type != "HELICOPTER":
            triggered.append("S1_AIR_OR_BOAT_ACCESS_ONLY")
            notes.append(f"{location.code} is isolated ({location.access_mode}); ground vehicles blocked.")
            status = "BLOCKED"

        if location.access_mode == "4X4_ONLY" and vehicle_type == "TRUCK":
            triggered.append("S2_4X4_REQUIRED")
            notes.append(f"{location.code} requires 4x4 clearance; standard trucks blocked.")
            status = "BLOCKED"

        if vehicle_type == "HELICOPTER":
            if weather.air_restricted:
                triggered.append("S3_AIR_WEATHER_LIMIT")
                notes.append(
                    f"Flight ceiling exceeded (wind {weather.effective_wind_kph} km/h, vis {weather.effective_visibility_km} km)."
                )
                status = "BLOCKED"
            elif weather.air_caution and status != "BLOCKED":
                triggered.append("S3_AIR_TURBULENCE_CAUTION")
                notes.append(
                    f"Elevated crosswinds/low visibility (wind {weather.effective_wind_kph} km/h, vis {weather.effective_visibility_km} km); experienced flight crew required."
                )
                status = "CAUTION"

        if vehicle_type in ("TRUCK", "CONVOY_4X4") and status != "BLOCKED":
            if vehicle_type == "TRUCK" and weather.effective_flood_depth_m >= 1.1:
                triggered.append("S4_FLOOD_DEPTH_TRUCK_LIMIT")
                notes.append(f"Flood depth {weather.effective_flood_depth_m}m exceeds standard truck wading limit (1.1m).")
                status = "BLOCKED"
            elif weather.effective_flood_depth_m >= 0.65 or route.route_risk_score >= 45.0:
                triggered.append("S4_CORRIDOR_HAZARD_CAUTION")
                notes.append(
                    f"Corridor risk {route.route_risk_score}/100 and flood depth {weather.effective_flood_depth_m}m; escort and waterproof cargo seal required."
                )
                status = "CAUTION"

        if not notes:
            notes.append("All deterministic safety checks passed; standard convoy protocols apply.")

        return SafetyAssessment(
            status=status,
            notes=" ".join(notes),
            rules_triggered=triggered or ["S_OK"],
        )
