from dataclasses import dataclass
from typing import Dict, List
from app.models import AffectedLocation, RoadCorridor


@dataclass
class LocationWeatherAssessment:
    location_code: str
    effective_wind_kph: float
    effective_rain_mm_hr: float
    effective_flood_depth_m: float
    effective_visibility_km: float
    weather_hazard_index: float
    air_restricted: bool
    air_caution: bool
    summary: str


class WeatherAgent:
    """Evaluates deterministic meteorological hazard indices and transport constraints."""

    name = "WeatherAgent"

    def evaluate(
        self,
        locations: List[AffectedLocation],
        corridors: List[RoadCorridor],
        multiplier: float = 1.0,
    ) -> Dict[str, object]:
        location_assessments: Dict[str, LocationWeatherAssessment] = {}
        high_hazard_zones: List[str] = []

        for loc in locations:
            eff_wind = round(loc.wind_kph * multiplier, 2)
            eff_rain = round(loc.rainfall_mm_hr * multiplier, 2)
            eff_flood = round(loc.flood_depth_m * multiplier, 2)
            eff_vis = round(max(0.1, loc.visibility_km / max(0.5, multiplier)), 2)

            wind_factor = min(1.0, eff_wind / 140.0)
            rain_factor = min(1.0, eff_rain / 90.0)
            flood_factor = min(1.0, eff_flood / 2.5)
            vis_factor = min(1.0, max(0.0, (5.0 - eff_vis) / 5.0))

            hazard_idx = round(
                0.25 * wind_factor + 0.25 * rain_factor + 0.35 * flood_factor + 0.15 * vis_factor,
                4,
            )

            air_restricted = eff_wind > 95.0 or eff_vis < 0.8
            air_caution = (not air_restricted) and (eff_wind > 70.0 or eff_vis < 2.0)

            if hazard_idx >= 0.65:
                high_hazard_zones.append(loc.code)

            summary = (
                f"Wind {eff_wind} km/h, Rain {eff_rain} mm/h, Flood {eff_flood} m, "
                f"Vis {eff_vis} km -> Hazard {hazard_idx:.2f}"
            )
            location_assessments[loc.code] = LocationWeatherAssessment(
                location_code=loc.code,
                effective_wind_kph=eff_wind,
                effective_rain_mm_hr=eff_rain,
                effective_flood_depth_m=eff_flood,
                effective_visibility_km=eff_vis,
                weather_hazard_index=hazard_idx,
                air_restricted=air_restricted,
                air_caution=air_caution,
                summary=summary,
            )

        blocked_corridors = [c.code for c in corridors if c.status == "BLOCKED"]
        degraded_corridors = [c.code for c in corridors if c.status == "DEGRADED"]

        return {
            "agent": self.name,
            "multiplier": multiplier,
            "assessments": location_assessments,
            "high_hazard_zones": high_hazard_zones,
            "blocked_corridors": blocked_corridors,
            "degraded_corridors": degraded_corridors,
            "trace": {
                "formula": "0.25*min(1,wind/140) + 0.25*min(1,rain/90) + 0.35*min(1,flood/2.5) + 0.15*clamp((5-vis)/5)",
                "multiplier": multiplier,
                "high_hazard_zones": high_hazard_zones,
                "blocked_corridors": blocked_corridors,
                "degraded_corridors": degraded_corridors,
                "per_location": {
                    code: {
                        "hazard_index": a.weather_hazard_index,
                        "air_restricted": a.air_restricted,
                        "air_caution": a.air_caution,
                        "summary": a.summary,
                    }
                    for code, a in location_assessments.items()
                },
            },
        }
