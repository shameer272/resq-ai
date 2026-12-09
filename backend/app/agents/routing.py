import heapq
import json
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from app.agents.weather import LocationWeatherAssessment
from app.models import AffectedLocation, Depot, RoadCorridor


@dataclass
class RouteOption:
    depot_code: str
    location_code: str
    vehicle_type: str
    feasible: bool
    route_summary: str
    corridor_codes: List[str]
    route_coords: List[List[float]]
    distance_km: float
    estimated_hours: float
    route_risk_score: float
    rejection_reason: str = ""


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


class RoutePlanningAgent:
    """Deterministic corridor-graph Dijkstra pathfinder across road, 4x4, and air modes."""

    name = "RoutePlanningAgent"

    @staticmethod
    def build_adjacency(
        corridors: List[RoadCorridor],
        vehicle_type: str,
    ) -> Dict[str, List[Tuple[str, RoadCorridor, bool]]]:
        adj: Dict[str, List[Tuple[str, RoadCorridor, bool]]] = {}
        for c in corridors:
            if c.surface_type == "AIR_CORRIDOR" or c.status == "BLOCKED":
                continue
            if vehicle_type == "TRUCK" and c.surface_type == "GRAVEL" and c.status == "DEGRADED":
                continue
            adj.setdefault(c.from_node, []).append((c.to_node, c, False))
            adj.setdefault(c.to_node, []).append((c.from_node, c, True))
        return adj

    def find_best_route(
        self,
        depot: Depot,
        location: AffectedLocation,
        corridors: List[RoadCorridor],
        node_coords: Dict[str, Tuple[float, float]],
        weather: LocationWeatherAssessment,
        vehicle_type: str,
        precomputed_adj: Optional[Dict[str, List[Tuple[str, RoadCorridor, bool]]]] = None,
    ) -> RouteOption:
        if depot.status == "OFFLINE":
            return RouteOption(
                depot_code=depot.code,
                location_code=location.code,
                vehicle_type=vehicle_type,
                feasible=False,
                route_summary="Depot offline",
                corridor_codes=[],
                route_coords=[],
                distance_km=0.0,
                estimated_hours=0.0,
                route_risk_score=100.0,
                rejection_reason=f"Depot {depot.code} is OFFLINE",
            )

        if vehicle_type == "TRUCK" and depot.fleet_trucks <= 0:
            return RouteOption(
                depot_code=depot.code,
                location_code=location.code,
                vehicle_type=vehicle_type,
                feasible=False,
                route_summary="No trucks available",
                corridor_codes=[],
                route_coords=[],
                distance_km=0.0,
                estimated_hours=0.0,
                route_risk_score=100.0,
                rejection_reason=f"Depot {depot.code} has 0 trucks",
            )
        if vehicle_type == "CONVOY_4X4" and depot.fleet_4x4 <= 0:
            return RouteOption(
                depot_code=depot.code,
                location_code=location.code,
                vehicle_type=vehicle_type,
                feasible=False,
                route_summary="No 4x4 vehicles available",
                corridor_codes=[],
                route_coords=[],
                distance_km=0.0,
                estimated_hours=0.0,
                route_risk_score=100.0,
                rejection_reason=f"Depot {depot.code} has 0 4x4 units",
            )
        if vehicle_type == "HELICOPTER":
            if not depot.has_helipad or depot.fleet_air <= 0:
                return RouteOption(
                    depot_code=depot.code,
                    location_code=location.code,
                    vehicle_type=vehicle_type,
                    feasible=False,
                    route_summary="No helicopter capability at depot",
                    corridor_codes=[],
                    route_coords=[],
                    distance_km=0.0,
                    estimated_hours=0.0,
                    route_risk_score=100.0,
                    rejection_reason=f"Depot {depot.code} lacks helipad or air fleet",
                )
            air_dist = round(max(5.0, haversine_km(depot.latitude, depot.longitude, location.latitude, location.longitude) * 1.08), 2)
            air_speed = 185.0 * (0.85 if weather.air_caution else 1.0)
            est_hours = round(air_dist / air_speed + 0.25, 2)
            risk_score = round(min(100.0, 15.0 + weather.weather_hazard_index * 55.0), 1)
            return RouteOption(
                depot_code=depot.code,
                location_code=location.code,
                vehicle_type="HELICOPTER",
                feasible=True,
                route_summary=f"Direct Air Corridor ({depot.code} -> {location.code})",
                corridor_codes=["AIR-DIRECT"],
                route_coords=[[depot.latitude, depot.longitude], [location.latitude, location.longitude]],
                distance_km=air_dist,
                estimated_hours=est_hours,
                route_risk_score=risk_score,
            )

        # Reuse precomputed adjacency list when supplied to avoid O(E) rebuilds in inner loops
        adj = precomputed_adj if precomputed_adj is not None else self.build_adjacency(corridors, vehicle_type)

        # Dijkstra minimizing weighted travel hours
        pq: List[Tuple[float, str, List[Tuple[RoadCorridor, bool]]]] = [(0.0, depot.code, [])]
        best_cost: Dict[str, float] = {depot.code: 0.0}
        chosen_path: Optional[List[Tuple[RoadCorridor, bool]]] = None

        while pq:
            cost, node, path = heapq.heappop(pq)
            if node == location.code:
                chosen_path = path
                break
            if cost > best_cost.get(node, float("inf")):
                continue
            for nxt, corr, reversed_dir in adj.get(node, []):
                speed = max(10.0, corr.base_speed_kph)
                if corr.status == "DEGRADED":
                    speed *= 0.55 if vehicle_type == "TRUCK" else 0.72
                weather_penalty = 1.0 + 0.55 * weather.weather_hazard_index
                edge_hours = (corr.distance_km / speed) * weather_penalty
                # Risk-adjusted cost keeps safer corridors preferred when times are close
                edge_cost = edge_hours * (1.0 + 0.35 * corr.flood_risk_index)
                new_cost = cost + edge_cost
                if new_cost < best_cost.get(nxt, float("inf")):
                    best_cost[nxt] = new_cost
                    heapq.heappush(pq, (new_cost, nxt, path + [(corr, reversed_dir)]))

        if not chosen_path:
            return RouteOption(
                depot_code=depot.code,
                location_code=location.code,
                vehicle_type=vehicle_type,
                feasible=False,
                route_summary="No passable ground route",
                corridor_codes=[],
                route_coords=[],
                distance_km=0.0,
                estimated_hours=0.0,
                route_risk_score=100.0,
                rejection_reason=f"All ground corridors from {depot.code} to {location.code} blocked or unsuitable for {vehicle_type}",
            )

        total_dist = 0.0
        total_hours = 0.0
        max_flood_risk = 0.0
        degraded_count = 0
        corridor_codes: List[str] = []
        coords: List[List[float]] = []

        for corr, rev in chosen_path:
            corridor_codes.append(corr.code)
            total_dist += corr.distance_km
            speed = max(10.0, corr.base_speed_kph)
            if corr.status == "DEGRADED":
                degraded_count += 1
                speed *= 0.55 if vehicle_type == "TRUCK" else 0.72
            total_hours += (corr.distance_km / speed) * (1.0 + 0.55 * weather.weather_hazard_index)
            max_flood_risk = max(max_flood_risk, corr.flood_risk_index)

            try:
                pts = json.loads(corr.waypoints_json)
            except json.JSONDecodeError:
                pts = []
            if not pts:
                f_coord = node_coords.get(corr.from_node)
                t_coord = node_coords.get(corr.to_node)
                pts = [list(f_coord), list(t_coord)] if f_coord and t_coord else []
            if rev:
                pts = list(reversed(pts))
            for pt in pts:
                if not coords or coords[-1] != pt:
                    coords.append(pt)

        route_risk = round(
            min(
                100.0,
                15.0 * degraded_count + 45.0 * max_flood_risk + 35.0 * weather.weather_hazard_index,
            ),
            1,
        )
        route_summary = f"{depot.code} -> {' -> '.join(corridor_codes)} -> {location.code}"

        return RouteOption(
            depot_code=depot.code,
            location_code=location.code,
            vehicle_type=vehicle_type,
            feasible=True,
            route_summary=route_summary,
            corridor_codes=corridor_codes,
            route_coords=coords,
            distance_km=round(total_dist, 2),
            estimated_hours=round(total_hours + 0.35, 2),
            route_risk_score=route_risk,
        )
