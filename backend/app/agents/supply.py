from typing import Dict, List, Tuple
from app.models import AffectedLocation, Depot


VEHICLE_CAPACITY_FACTOR = {
    "TRUCK": 1.0,
    "CONVOY_4X4": 0.6,
    "HELICOPTER": 0.35,
}

RESOURCE_META: Dict[str, Tuple[str, int]] = {
    # resource_type: (unit, max_truck_payload_cap)
    "medical_kits": ("kits", 120),
    "water_liters": ("liters", 3500),
    "food_rations": ("rations", 1500),
    "shelter_kits": ("kits", 150),
    "fuel_liters": ("liters", 800),
}

RESOURCE_ORDER = [
    "medical_kits",
    "water_liters",
    "food_rations",
    "shelter_kits",
    "fuel_liters",
]


class SupplyAgent:
    """Allocates available depot inventory to priority demands without over-committing stock."""

    name = "SupplyAgent"

    def build_virtual_pool(self, depots: List[Depot]) -> Dict[int, Dict[str, int]]:
        pool: Dict[int, Dict[str, int]] = {}
        for d in depots:
            pool[d.id] = {item.resource_type: max(0, item.quantity_available) for item in d.inventory_items}
        return pool

    def compute_allocation(
        self,
        depot: Depot,
        location: AffectedLocation,
        vehicle_type: str,
        virtual_pool: Dict[int, Dict[str, int]],
    ) -> List[Dict[str, object]]:
        demands = {
            "medical_kits": location.demand_medical_kits,
            "water_liters": location.demand_water_liters,
            "food_rations": location.demand_food_rations,
            "shelter_kits": location.demand_shelter_kits,
            "fuel_liters": location.demand_fuel_liters,
        }

        cap_factor = VEHICLE_CAPACITY_FACTOR.get(vehicle_type, 0.5)
        depot_stock = virtual_pool.get(depot.id, {})
        allocated: List[Dict[str, object]] = []

        for rtype in RESOURCE_ORDER:
            needed = demands.get(rtype, 0)
            available = depot_stock.get(rtype, 0)
            if needed <= 0 or available <= 0:
                continue
            unit, base_cap = RESOURCE_META[rtype]
            max_load = max(1, int(base_cap * cap_factor))
            qty = min(needed, available, max_load)
            if qty > 0:
                allocated.append({"resource_type": rtype, "unit": unit, "quantity": qty})

        return allocated

    def commit_virtual_allocation(
        self,
        depot_id: int,
        items: List[Dict[str, object]],
        virtual_pool: Dict[int, Dict[str, int]],
    ) -> None:
        stock = virtual_pool.get(depot_id, {})
        for item in items:
            rtype = str(item["resource_type"])
            qty = int(item["quantity"])
            stock[rtype] = max(0, stock.get(rtype, 0) - qty)

    def summarize_supply_gap(
        self,
        locations: List[AffectedLocation],
        depots: List[Depot],
        proposals: List[Dict[str, object]],
    ) -> Dict[str, object]:
        required = {r: 0 for r in RESOURCE_ORDER}
        for loc in locations:
            required["medical_kits"] += loc.demand_medical_kits
            required["water_liters"] += loc.demand_water_liters
            required["food_rations"] += loc.demand_food_rations
            required["shelter_kits"] += loc.demand_shelter_kits
            required["fuel_liters"] += loc.demand_fuel_liters

        available = {r: 0 for r in RESOURCE_ORDER}
        for d in depots:
            for item in d.inventory_items:
                if item.resource_type in available:
                    available[item.resource_type] += max(0, item.quantity_available)

        allocated = {r: 0 for r in RESOURCE_ORDER}
        allocated_by_loc: Dict[str, Dict[str, int]] = {}
        for p in proposals:
            loc_code = p["location"].code
            loc_alloc = allocated_by_loc.setdefault(loc_code, {r: 0 for r in RESOURCE_ORDER})
            for item in p["allocation"]:
                rtype = str(item["resource_type"])
                qty = int(item["quantity"])
                if rtype in allocated:
                    allocated[rtype] += qty
                    loc_alloc[rtype] += qty

        remaining_shortages = {
            r: max(0, required[r] - allocated[r]) for r in RESOURCE_ORDER
        }
        depot_stock_deficits = {
            r: max(0, required[r] - available[r]) for r in RESOURCE_ORDER
        }

        per_location_shortages = []
        for loc in locations:
            loc_alloc = allocated_by_loc.get(loc.code, {})
            unmet = {
                "medical_kits": max(0, loc.demand_medical_kits - loc_alloc.get("medical_kits", 0)),
                "water_liters": max(0, loc.demand_water_liters - loc_alloc.get("water_liters", 0)),
                "food_rations": max(0, loc.demand_food_rations - loc_alloc.get("food_rations", 0)),
                "shelter_kits": max(0, loc.demand_shelter_kits - loc_alloc.get("shelter_kits", 0)),
                "fuel_liters": max(0, loc.demand_fuel_liters - loc_alloc.get("fuel_liters", 0)),
            }
            if sum(unmet.values()) > 0:
                per_location_shortages.append({"location_code": loc.code, "unmet_after_proposed": unmet})

        return {
            "required_supplies": required,
            "available_supplies": available,
            "allocated_in_proposals": allocated,
            "remaining_shortages_after_wave": remaining_shortages,
            "network_stock_deficits": depot_stock_deficits,
            "per_location_remaining_shortages": per_location_shortages,
        }
