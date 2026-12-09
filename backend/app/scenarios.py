import copy
from typing import Any, Dict, List

BASE_DEPOTS: List[Dict[str, Any]] = [
    {
        "code": "DEP-CENTRAL",
        "name": "Central Logistics Hub (Cuddalore)",
        "region": "Central Delta",
        "latitude": 11.748,
        "longitude": 79.680,
        "has_helipad": True,
        "fleet_trucks": 5,
        "fleet_4x4": 3,
        "fleet_air": 1,
        "status": "OPERATIONAL",
        "inventory": [
            ("water_liters", "liters", 22000, 3500, 4000),
            ("food_rations", "rations", 9500, 1500, 2000),
            ("medical_kits", "kits", 420, 80, 100),
            ("shelter_kits", "kits", 640, 120, 120),
            ("fuel_liters", "liters", 5400, 800, 1000),
        ],
    },
    {
        "code": "DEP-NORTH",
        "name": "Northern Staging Base (Villupuram)",
        "region": "North Corridor",
        "latitude": 11.940,
        "longitude": 79.490,
        "has_helipad": False,
        "fleet_trucks": 4,
        "fleet_4x4": 2,
        "fleet_air": 0,
        "status": "OPERATIONAL",
        "inventory": [
            ("water_liters", "liters", 16000, 0, 3000),
            ("food_rations", "rations", 7200, 0, 1500),
            ("medical_kits", "kits", 240, 0, 80),
            ("shelter_kits", "kits", 480, 0, 100),
            ("fuel_liters", "liters", 4200, 0, 800),
        ],
    },
    {
        "code": "DEP-AIR",
        "name": "Airfield Forward Depot (Neyveli)",
        "region": "West Highland",
        "latitude": 11.610,
        "longitude": 79.450,
        "has_helipad": True,
        "fleet_trucks": 2,
        "fleet_4x4": 3,
        "fleet_air": 2,
        "status": "OPERATIONAL",
        "inventory": [
            ("water_liters", "liters", 9000, 0, 2000),
            ("food_rations", "rations", 4800, 0, 1000),
            ("medical_kits", "kits", 360, 0, 75),
            ("shelter_kits", "kits", 300, 0, 60),
            ("fuel_liters", "liters", 6200, 0, 1000),
        ],
    },
]

BASE_LOCATIONS: List[Dict[str, Any]] = [
    {
        "code": "LOC-DELTA",
        "name": "Killai Estuarine Ward",
        "district": "Cuddalore Coastal",
        "latitude": 11.462,
        "longitude": 79.792,
        "population_total": 14200,
        "population_affected": 11800,
        "vulnerable_count": 3400,
        "medical_urgency_index": 0.92,
        "infrastructure_damage_index": 0.88,
        "shelter_deficit_ratio": 0.78,
        "hours_since_resupply": 38.0,
        "wind_kph": 64.0,
        "rainfall_mm_hr": 38.0,
        "flood_depth_m": 1.65,
        "visibility_km": 2.8,
        "demand_water_liters": 4200,
        "demand_food_rations": 1800,
        "demand_medical_kits": 110,
        "demand_shelter_kits": 160,
        "demand_fuel_liters": 500,
        "access_mode": "AIR_OR_BOAT",
        "status": "ACTIVE_EMERGENCY",
    },
    {
        "code": "LOC-ISLAND",
        "name": "Pichavaram Mangrove Hamlet",
        "district": "Chidambaram Estuary",
        "latitude": 11.425,
        "longitude": 79.780,
        "population_total": 6500,
        "population_affected": 5900,
        "vulnerable_count": 1850,
        "medical_urgency_index": 0.86,
        "infrastructure_damage_index": 0.84,
        "shelter_deficit_ratio": 0.72,
        "hours_since_resupply": 42.0,
        "wind_kph": 68.0,
        "rainfall_mm_hr": 41.0,
        "flood_depth_m": 1.45,
        "visibility_km": 2.4,
        "demand_water_liters": 2400,
        "demand_food_rations": 1100,
        "demand_medical_kits": 85,
        "demand_shelter_kits": 110,
        "demand_fuel_liters": 320,
        "access_mode": "AIR_OR_BOAT",
        "status": "ACTIVE_EMERGENCY",
    },
    {
        "code": "LOC-COAST",
        "name": "Parangipettai Coastal Shelter",
        "district": "Cuddalore South",
        "latitude": 11.505,
        "longitude": 79.756,
        "population_total": 22000,
        "population_affected": 16400,
        "vulnerable_count": 4100,
        "medical_urgency_index": 0.76,
        "infrastructure_damage_index": 0.72,
        "shelter_deficit_ratio": 0.64,
        "hours_since_resupply": 28.0,
        "wind_kph": 56.0,
        "rainfall_mm_hr": 29.0,
        "flood_depth_m": 0.85,
        "visibility_km": 3.5,
        "demand_water_liters": 5200,
        "demand_food_rations": 2200,
        "demand_medical_kits": 95,
        "demand_shelter_kits": 190,
        "demand_fuel_liters": 650,
        "access_mode": "4X4_ONLY",
        "status": "ACTIVE_EMERGENCY",
    },
    {
        "code": "LOC-RIVER",
        "name": "Chidambaram Lowland Camp",
        "district": "Chidambaram",
        "latitude": 11.402,
        "longitude": 79.692,
        "population_total": 31000,
        "population_affected": 14800,
        "vulnerable_count": 2900,
        "medical_urgency_index": 0.62,
        "infrastructure_damage_index": 0.54,
        "shelter_deficit_ratio": 0.48,
        "hours_since_resupply": 20.0,
        "wind_kph": 44.0,
        "rainfall_mm_hr": 22.0,
        "flood_depth_m": 0.48,
        "visibility_km": 4.8,
        "demand_water_liters": 4800,
        "demand_food_rations": 1900,
        "demand_medical_kits": 70,
        "demand_shelter_kits": 140,
        "demand_fuel_liters": 600,
        "access_mode": "ROAD",
        "status": "ACTIVE_EMERGENCY",
    },
    {
        "code": "LOC-NORTH",
        "name": "Marakkanam Coastal Zone",
        "district": "Villupuram Coast",
        "latitude": 12.185,
        "longitude": 79.935,
        "population_total": 18500,
        "population_affected": 8900,
        "vulnerable_count": 1750,
        "medical_urgency_index": 0.48,
        "infrastructure_damage_index": 0.52,
        "shelter_deficit_ratio": 0.58,
        "hours_since_resupply": 24.0,
        "wind_kph": 48.0,
        "rainfall_mm_hr": 18.0,
        "flood_depth_m": 0.42,
        "visibility_km": 5.2,
        "demand_water_liters": 3200,
        "demand_food_rations": 1400,
        "demand_medical_kits": 50,
        "demand_shelter_kits": 130,
        "demand_fuel_liters": 450,
        "access_mode": "ROAD",
        "status": "ACTIVE_EMERGENCY",
    },
    {
        "code": "LOC-INLAND",
        "name": "Panruti Relief Assembly",
        "district": "Cuddalore Inland",
        "latitude": 11.774,
        "longitude": 79.552,
        "population_total": 26000,
        "population_affected": 6200,
        "vulnerable_count": 950,
        "medical_urgency_index": 0.28,
        "infrastructure_damage_index": 0.24,
        "shelter_deficit_ratio": 0.22,
        "hours_since_resupply": 9.0,
        "wind_kph": 32.0,
        "rainfall_mm_hr": 10.0,
        "flood_depth_m": 0.15,
        "visibility_km": 7.5,
        "demand_water_liters": 1800,
        "demand_food_rations": 800,
        "demand_medical_kits": 25,
        "demand_shelter_kits": 40,
        "demand_fuel_liters": 300,
        "access_mode": "ROAD",
        "status": "STABILIZING",
    },
]

BASE_CORRIDORS: List[Dict[str, Any]] = [
    {
        "code": "COR-NH32-A",
        "name": "Villupuram - Panruti Highway",
        "from_node": "DEP-NORTH",
        "to_node": "LOC-INLAND",
        "distance_km": 23.5,
        "base_speed_kph": 55.0,
        "status": "OPEN",
        "surface_type": "PAVED",
        "flood_risk_index": 0.12,
        "waypoints": [[11.940, 79.490], [11.860, 79.520], [11.774, 79.552]],
        "notes": "Primary northern paved arterial, clear for heavy trucks.",
    },
    {
        "code": "COR-ECR-N",
        "name": "Villupuram - Marakkanam Relief Road",
        "from_node": "DEP-NORTH",
        "to_node": "LOC-NORTH",
        "distance_km": 58.0,
        "base_speed_kph": 48.0,
        "status": "DEGRADED",
        "surface_type": "PAVED",
        "flood_risk_index": 0.34,
        "waypoints": [[11.940, 79.490], [12.060, 79.710], [12.185, 79.935]],
        "notes": "Standing water on coastal shoulder; reduced convoy speed.",
    },
    {
        "code": "COR-INL-CEN",
        "name": "Panruti - Cuddalore Hub Link",
        "from_node": "LOC-INLAND",
        "to_node": "DEP-CENTRAL",
        "distance_km": 16.5,
        "base_speed_kph": 52.0,
        "status": "OPEN",
        "surface_type": "PAVED",
        "flood_risk_index": 0.15,
        "waypoints": [[11.774, 79.552], [11.760, 79.615], [11.748, 79.680]],
        "notes": "Dry elevated highway link.",
    },
    {
        "code": "COR-AIR-INL",
        "name": "Neyveli Airfield - Panruti Road",
        "from_node": "DEP-AIR",
        "to_node": "LOC-INLAND",
        "distance_km": 22.0,
        "base_speed_kph": 50.0,
        "status": "OPEN",
        "surface_type": "PAVED",
        "flood_risk_index": 0.10,
        "waypoints": [[11.610, 79.450], [11.695, 79.500], [11.774, 79.552]],
        "notes": "All-weather industrial feeder.",
    },
    {
        "code": "COR-CEN-COAST",
        "name": "Cuddalore - Parangipettai Coastal Road",
        "from_node": "DEP-CENTRAL",
        "to_node": "LOC-COAST",
        "distance_km": 29.5,
        "base_speed_kph": 40.0,
        "status": "DEGRADED",
        "surface_type": "PAVED",
        "flood_risk_index": 0.58,
        "waypoints": [[11.748, 79.680], [11.625, 79.725], [11.505, 79.756]],
        "notes": "Partial tidal inundation; high-clearance 4x4 recommended.",
    },
    {
        "code": "COR-INL-RIV",
        "name": "Neyveli - Chidambaram Inland Bypass",
        "from_node": "DEP-AIR",
        "to_node": "LOC-RIVER",
        "distance_km": 36.0,
        "base_speed_kph": 46.0,
        "status": "OPEN",
        "surface_type": "PAVED",
        "flood_risk_index": 0.24,
        "waypoints": [[11.610, 79.450], [11.505, 79.575], [11.402, 79.692]],
        "notes": "Inland levee road remains passable for standard trucks.",
    },
    {
        "code": "COR-RIV-COAST",
        "name": "Chidambaram - Parangipettai Link",
        "from_node": "LOC-RIVER",
        "to_node": "LOC-COAST",
        "distance_km": 15.0,
        "base_speed_kph": 35.0,
        "status": "DEGRADED",
        "surface_type": "GRAVEL",
        "flood_risk_index": 0.52,
        "waypoints": [[11.402, 79.692], [11.455, 79.724], [11.505, 79.756]],
        "notes": "Washed gravel embankment; 4x4 only.",
    },
    {
        "code": "COR-BRIDGE-01",
        "name": "Vellar Estuary Bridge (Parangipettai - Killai)",
        "from_node": "LOC-COAST",
        "to_node": "LOC-DELTA",
        "distance_km": 7.5,
        "base_speed_kph": 35.0,
        "status": "BLOCKED",
        "surface_type": "PAVED",
        "flood_risk_index": 0.96,
        "waypoints": [[11.505, 79.756], [11.482, 79.776], [11.462, 79.792]],
        "notes": "BLOCKED: Bridge approach washed out by storm surge; air/boat only.",
    },
    {
        "code": "COR-RIV-ISL",
        "name": "Chidambaram - Pichavaram Causeway",
        "from_node": "LOC-RIVER",
        "to_node": "LOC-ISLAND",
        "distance_km": 11.5,
        "base_speed_kph": 30.0,
        "status": "BLOCKED",
        "surface_type": "GRAVEL",
        "flood_risk_index": 0.94,
        "waypoints": [[11.402, 79.692], [11.414, 79.736], [11.425, 79.780]],
        "notes": "BLOCKED: Submerged causeway under 1.45m brackish floodwater.",
    },
]

SCENARIO_CATALOG: List[Dict[str, str]] = [
    {
        "id": "cyclone_kaveri",
        "name": "Cyclone Kaveri — Coastal Delta Flood Response (Simulated)",
        "description": "Coastal cyclone surge isolating estuary islands with mixed road, 4x4, and helicopter corridors.",
        "focus": "Balanced multi-modal dispatch & severity prioritization",
    },
    {
        "id": "blocked_bridge_flood",
        "name": "Blocked Bridge Flood Emergency — Multi-Corridor Cutoff (Simulated)",
        "description": "Major river bridge collapses cut off Central Hub ground and air legs, forcing northern detours and caution-flagged 4x4 convoys.",
        "focus": "Blocked corridor avoidance, safety caution rules, and detour routing",
    },
    {
        "id": "remote_medical_shortage",
        "name": "Remote Village Medical Shortage — Highland & Island Outbreak (Simulated)",
        "description": "Acute medical outbreak in remote wards while Central & Northern depots run critically low on medical kits.",
        "focus": "Cross-depot scarcity allocation, airlift triage, and shortage reporting",
    },
]


def get_scenario_blueprint(scenario_id: str) -> Dict[str, Any]:
    depots = copy.deepcopy(BASE_DEPOTS)
    locations = copy.deepcopy(BASE_LOCATIONS)
    corridors = copy.deepcopy(BASE_CORRIDORS)
    meta = next((s for s in SCENARIO_CATALOG if s["id"] == scenario_id), SCENARIO_CATALOG[0])

    if scenario_id == "blocked_bridge_flood":
        # Central Hub helipad flooded & southern coastal road/bridge links severed
        depots[0]["has_helipad"] = False
        depots[0]["fleet_air"] = 0
        depots[0]["status"] = "LIMITED"
        for c in corridors:
            if c["code"] in ("COR-CEN-COAST", "COR-INL-CEN"):
                c["status"] = "BLOCKED"
                c["flood_risk_index"] = 0.95
                c["notes"] = "BLOCKED: River bridge span submerged during peak flood crest."
            elif c["code"] == "COR-INL-RIV":
                c["status"] = "DEGRADED"
                c["flood_risk_index"] = 0.68
                c["notes"] = "DEGRADED: Levee overflow; caution escort required."
        for loc in locations:
            if loc["code"] == "LOC-RIVER":
                loc["flood_depth_m"] = 0.92
                loc["access_mode"] = "4X4_ONLY"
                loc["hours_since_resupply"] = 34.0
            elif loc["code"] == "LOC-COAST":
                loc["flood_depth_m"] = 1.25
                loc["wind_kph"] = 74.0
            elif loc["code"] == "LOC-INLAND":
                loc["flood_depth_m"] = 0.72
                loc["demand_water_liters"] = 3400
                loc["status"] = "ACTIVE_EMERGENCY"

    elif scenario_id == "remote_medical_shortage":
        # Deplete medical kits at DEP-CENTRAL and DEP-NORTH so DEP-AIR must supply & shortages surface
        depots[0]["inventory"][2] = ("medical_kits", "kits", 20, 0, 100)
        depots[0]["inventory"][0] = ("water_liters", "liters", 5500, 0, 4000)
        depots[1]["inventory"][2] = ("medical_kits", "kits", 35, 0, 80)
        depots[2]["inventory"][2] = ("medical_kits", "kits", 210, 0, 75)
        for loc in locations:
            if loc["code"] == "LOC-ISLAND":
                loc["medical_urgency_index"] = 0.98
                loc["demand_medical_kits"] = 220
                loc["hours_since_resupply"] = 48.0
            elif loc["code"] == "LOC-DELTA":
                loc["medical_urgency_index"] = 0.95
                loc["demand_medical_kits"] = 180
            elif loc["code"] == "LOC-NORTH":
                loc["medical_urgency_index"] = 0.91
                loc["demand_medical_kits"] = 140
                loc["access_mode"] = "4X4_ONLY"
                loc["flood_depth_m"] = 0.78
            elif loc["code"] == "LOC-COAST":
                loc["medical_urgency_index"] = 0.85
                loc["demand_medical_kits"] = 120

    return {
        "id": meta["id"],
        "name": meta["name"],
        "depots": depots,
        "locations": locations,
        "corridors": corridors,
    }
