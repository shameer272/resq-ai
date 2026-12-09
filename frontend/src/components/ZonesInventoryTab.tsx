"use client";

import React, { useState } from "react";
import { Boxes, Edit3, MapPinned, Plus, Route } from "lucide-react";
import type { AffectedLocation, Depot, RoadCorridor, UserRole } from "@/types/resq";

interface ZonesInventoryTabProps {
  locations: AffectedLocation[];
  depots: Depot[];
  corridors: RoadCorridor[];
  userRole: UserRole;
  onCreateLocation: (payload: {
    code: string;
    name: string;
    district: string;
    latitude: number;
    longitude: number;
    population_total: number;
    population_affected: number;
    vulnerable_count: number;
    medical_urgency_index: number;
    infrastructure_damage_index: number;
    shelter_deficit_ratio: number;
    hours_since_resupply: number;
    wind_kph: number;
    rainfall_mm_hr: number;
    flood_depth_m: number;
    visibility_km: number;
    demand_water_liters: number;
    demand_food_rations: number;
    demand_medical_kits: number;
    demand_shelter_kits: number;
    demand_fuel_liters: number;
    access_mode: "ROAD" | "4X4_ONLY" | "AIR_OR_BOAT";
  }) => Promise<void>;
  onUpdateLocation: (id: number, patch: Partial<AffectedLocation>) => Promise<void>;
  onAdjustInventory: (itemId: number, delta: number, reason: string) => Promise<void>;
  onUpdateCorridor: (
    corridorId: number,
    status: "OPEN" | "DEGRADED" | "BLOCKED",
    notes: string
  ) => Promise<void>;
}

export function ZonesInventoryTab({
  locations,
  depots,
  corridors,
  userRole,
  onCreateLocation,
  onUpdateLocation,
  onAdjustInventory,
  onUpdateCorridor,
}: ZonesInventoryTabProps) {
  const canEdit = userRole === "commander" || userRole === "operator";
  const [showAddLoc, setShowAddLoc] = useState(false);
  const [newCode, setNewCode] = useState("LOC-SOUTH");
  const [newName, setNewName] = useState("Sirkazhi Lowland Camp");
  const [newDistrict, setNewDistrict] = useState("Mayiladuthurai");
  const [newLat, setNewLat] = useState(11.24);
  const [newLon, setNewLon] = useState(79.74);
  const [newPopAffected, setNewPopAffected] = useState(6500);
  const [newFlood, setNewFlood] = useState(0.95);
  const [newAccess, setNewAccess] = useState<"ROAD" | "4X4_ONLY" | "AIR_OR_BOAT">("4X4_ONLY");
  const [creatingLoc, setCreatingLoc] = useState(false);

  const [editingLoc, setEditingLoc] = useState<AffectedLocation | null>(null);
  const [floodVal, setFloodVal] = useState(0);
  const [medNeedVal, setMedNeedVal] = useState(0);
  const [waterNeedVal, setWaterNeedVal] = useState(0);
  const [accessVal, setAccessVal] = useState<"ROAD" | "4X4_ONLY" | "AIR_OR_BOAT">("ROAD");
  const [savingLoc, setSavingLoc] = useState(false);

  const [busyInvId, setBusyInvId] = useState<number | null>(null);
  const [busyCorridorId, setBusyCorridorId] = useState<number | null>(null);

  function openEdit(loc: AffectedLocation) {
    setEditingLoc(loc);
    setFloodVal(loc.flood_depth_m);
    setMedNeedVal(loc.demand_medical_kits);
    setWaterNeedVal(loc.demand_water_liters);
    setAccessVal(loc.access_mode);
  }

  async function saveLocEdit(e: React.FormEvent) {
    e.preventDefault();
    if (!editingLoc) return;
    setSavingLoc(true);
    try {
      await onUpdateLocation(editingLoc.id, {
        flood_depth_m: floodVal,
        demand_medical_kits: medNeedVal,
        demand_water_liters: waterNeedVal,
        access_mode: accessVal,
      });
      setEditingLoc(null);
    } finally {
      setSavingLoc(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Affected Locations */}
      <section className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <MapPinned className="w-4 h-4 text-rose-400" />
            Affected Locations & Demand (Simulated Scenario)
          </h3>
          <div className="flex items-center gap-3">
            <span className="text-[11px] text-slate-400">
              Changes immediately recalculate deterministic severity scores
            </span>
            {canEdit && (
              <button
                type="button"
                onClick={() => setShowAddLoc((s) => !s)}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-100 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              >
                <Plus className="w-3.5 h-3.5 text-cyan-400" />
                Add Affected Zone
              </button>
            )}
          </div>
        </div>

        {showAddLoc && canEdit && (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setCreatingLoc(true);
              try {
                await onCreateLocation({
                  code: newCode.trim().toUpperCase(),
                  name: newName.trim(),
                  district: newDistrict.trim(),
                  latitude: newLat,
                  longitude: newLon,
                  population_total: Math.max(10000, newPopAffected + 2000),
                  population_affected: newPopAffected,
                  vulnerable_count: Math.round(newPopAffected * 0.25),
                  medical_urgency_index: 0.72,
                  infrastructure_damage_index: 0.68,
                  shelter_deficit_ratio: 0.55,
                  hours_since_resupply: 24,
                  wind_kph: 52,
                  rainfall_mm_hr: 26,
                  flood_depth_m: newFlood,
                  visibility_km: 3.2,
                  demand_water_liters: 2600,
                  demand_food_rations: 1100,
                  demand_medical_kits: 65,
                  demand_shelter_kits: 100,
                  demand_fuel_liters: 350,
                  access_mode: newAccess,
                });
                setShowAddLoc(false);
              } finally {
                setCreatingLoc(false);
              }
            }}
            className="p-4 rounded-xl bg-slate-950 border border-cyan-500/40 space-y-3"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-cyan-300">
                Add Simulated Affected Zone
              </span>
              <button
                type="button"
                onClick={() => setShowAddLoc(false)}
                className="text-xs text-slate-400 hover:text-white cursor-pointer"
              >
                Cancel
              </button>
            </div>
            <div className="grid sm:grid-cols-4 gap-3 text-xs">
              <div>
                <label htmlFor="new-loc-code" className="block text-slate-300 mb-1">Zone Code</label>
                <input
                  id="new-loc-code"
                  type="text"
                  required
                  value={newCode}
                  onChange={(e) => setNewCode(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                />
              </div>
              <div>
                <label htmlFor="new-loc-name" className="block text-slate-300 mb-1">Zone Name</label>
                <input
                  id="new-loc-name"
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                />
              </div>
              <div>
                <label htmlFor="new-loc-district" className="block text-slate-300 mb-1">District</label>
                <input
                  id="new-loc-district"
                  type="text"
                  required
                  value={newDistrict}
                  onChange={(e) => setNewDistrict(e.target.value)}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                />
              </div>
              <div>
                <label htmlFor="new-loc-access" className="block text-slate-300 mb-1">Access Mode</label>
                <select
                  id="new-loc-access"
                  value={newAccess}
                  onChange={(e) => setNewAccess(e.target.value as "ROAD" | "4X4_ONLY" | "AIR_OR_BOAT")}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                >
                  <option value="ROAD">ROAD</option>
                  <option value="4X4_ONLY">4X4_ONLY</option>
                  <option value="AIR_OR_BOAT">AIR_OR_BOAT</option>
                </select>
              </div>
            </div>
            <div className="grid sm:grid-cols-4 gap-3 text-xs">
              <div>
                <label htmlFor="new-loc-lat" className="block text-slate-300 mb-1">Latitude</label>
                <input
                  id="new-loc-lat"
                  type="number"
                  step="0.001"
                  value={newLat}
                  onChange={(e) => setNewLat(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                />
              </div>
              <div>
                <label htmlFor="new-loc-lon" className="block text-slate-300 mb-1">Longitude</label>
                <input
                  id="new-loc-lon"
                  type="number"
                  step="0.001"
                  value={newLon}
                  onChange={(e) => setNewLon(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                />
              </div>
              <div>
                <label htmlFor="new-loc-pop" className="block text-slate-300 mb-1">Affected Pop.</label>
                <input
                  id="new-loc-pop"
                  type="number"
                  min={100}
                  value={newPopAffected}
                  onChange={(e) => setNewPopAffected(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                />
              </div>
              <div>
                <label htmlFor="new-loc-flood" className="block text-slate-300 mb-1">Flood Depth (m)</label>
                <input
                  id="new-loc-flood"
                  type="number"
                  step="0.05"
                  min={0}
                  max={15}
                  value={newFlood}
                  onChange={(e) => setNewFlood(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={creatingLoc}
              className="px-3.5 py-1.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-semibold cursor-pointer"
            >
              {creatingLoc ? "Creating Zone..." : "Create & Score Zone"}
            </button>
          </form>
        )}

        {editingLoc && (
          <form
            onSubmit={saveLocEdit}
            className="p-4 rounded-xl bg-slate-950 border border-cyan-500/40 space-y-3"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-cyan-300">
                Edit Simulated Parameters: {editingLoc.code} ({editingLoc.name})
              </span>
              <button
                type="button"
                onClick={() => setEditingLoc(null)}
                className="text-xs text-slate-400 hover:text-white cursor-pointer"
              >
                Cancel
              </button>
            </div>
            <div className="grid sm:grid-cols-4 gap-3 text-xs">
              <div>
                <label htmlFor="edit-loc-flood" className="block text-slate-300 mb-1">Flood Depth (m)</label>
                <input
                  id="edit-loc-flood"
                  type="number"
                  step="0.05"
                  min={0}
                  max={15}
                  value={floodVal}
                  onChange={(e) => setFloodVal(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                />
              </div>
              <div>
                <label htmlFor="edit-loc-med" className="block text-slate-300 mb-1">Medical Kits Demand</label>
                <input
                  id="edit-loc-med"
                  type="number"
                  min={0}
                  max={50000}
                  value={medNeedVal}
                  onChange={(e) => setMedNeedVal(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                />
              </div>
              <div>
                <label htmlFor="edit-loc-water" className="block text-slate-300 mb-1">Water Demand (L)</label>
                <input
                  id="edit-loc-water"
                  type="number"
                  min={0}
                  max={500000}
                  value={waterNeedVal}
                  onChange={(e) => setWaterNeedVal(Number(e.target.value))}
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                />
              </div>
              <div>
                <label htmlFor="edit-loc-access" className="block text-slate-300 mb-1">Access Mode</label>
                <select
                  id="edit-loc-access"
                  value={accessVal}
                  onChange={(e) =>
                    setAccessVal(e.target.value as "ROAD" | "4X4_ONLY" | "AIR_OR_BOAT")
                  }
                  className="w-full px-2.5 py-1.5 rounded bg-slate-900 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                >
                  <option value="ROAD">ROAD</option>
                  <option value="4X4_ONLY">4X4_ONLY</option>
                  <option value="AIR_OR_BOAT">AIR_OR_BOAT</option>
                </select>
              </div>
            </div>
            <button
              type="submit"
              disabled={savingLoc}
              className="px-3.5 py-1.5 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-semibold cursor-pointer"
            >
              {savingLoc ? "Saving..." : "Save & Recalculate Severity"}
            </button>
          </form>
        )}

        <div
          tabIndex={0}
          role="region"
          aria-label="Affected locations and demand table"
          className="overflow-x-auto rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
        >
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-3">Zone</th>
                <th className="py-2 pr-3">Severity</th>
                <th className="py-2 pr-3">Affected</th>
                <th className="py-2 pr-3">Access</th>
                <th className="py-2 pr-3">Flood / Wind</th>
                <th className="py-2 pr-3">Unmet Demand</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {locations.map((loc) => (
                <tr key={loc.id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 pr-3">
                    <div className="font-semibold text-slate-100">{loc.name}</div>
                    <div className="font-mono text-[11px] text-slate-400">
                      {loc.code} &middot; {loc.status}
                    </div>
                  </td>
                  <td className="py-2.5 pr-3">
                    <span className="font-bold text-white">{loc.severity_score}</span>{" "}
                    <span className="text-[11px] text-slate-400">
                      ({loc.severity_tier})
                    </span>
                  </td>
                  <td className="py-2.5 pr-3 text-slate-300">
                    {loc.population_affected.toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-[11px] text-cyan-300">
                    {loc.access_mode}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-300">
                    {loc.flood_depth_m}m / {loc.wind_kph} km/h
                  </td>
                  <td className="py-2.5 pr-3 text-slate-300 font-mono text-[11px]">
                    W:{loc.demand_water_liters}L &middot; M:{loc.demand_medical_kits} &middot; F:{loc.demand_food_rations}
                  </td>
                  <td className="py-2.5">
                    {canEdit ? (
                      <button
                        type="button"
                        onClick={() => openEdit(loc)}
                        className="inline-flex items-center gap-1 px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 cursor-pointer"
                      >
                        <Edit3 className="w-3 h-3" /> Edit
                      </button>
                    ) : (
                      <span className="text-slate-500">Read-only</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Road Corridors */}
      <section className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <Route className="w-4 h-4 text-amber-400" />
          Transport Corridors (Toggle Status & Re-run Agents)
        </h3>
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
          {corridors.map((c) => (
            <div
              key={c.id}
              className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 space-y-2 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono font-semibold text-slate-200">{c.code}</span>
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                    c.status === "OPEN"
                      ? "bg-emerald-500/20 text-emerald-300"
                      : c.status === "DEGRADED"
                      ? "bg-amber-500/20 text-amber-300"
                      : "bg-rose-500/20 text-rose-300"
                  }`}
                >
                  {c.status}
                </span>
              </div>
              <div className="text-slate-200 font-medium">{c.name}</div>
              <div className="text-slate-400">
                {c.from_node} &harr; {c.to_node} &middot; {c.distance_km} km ({c.surface_type})
              </div>
              {canEdit && (
                <div className="flex gap-1.5 pt-1">
                  {(["OPEN", "DEGRADED", "BLOCKED"] as const).map((st) => (
                    <button
                      key={st}
                      type="button"
                      disabled={busyCorridorId === c.id || c.status === st}
                      onClick={async () => {
                        setBusyCorridorId(c.id);
                        try {
                          await onUpdateCorridor(
                            c.id,
                            st,
                            `Corridor manually set to ${st} by operations desk.`
                          );
                        } finally {
                          setBusyCorridorId(null);
                        }
                      }}
                      className={`px-2 py-1 rounded text-[10px] font-medium border cursor-pointer ${
                        c.status === st
                          ? "bg-slate-800 border-cyan-500/50 text-cyan-300"
                          : "bg-slate-900 border-slate-700 text-slate-400 hover:text-white"
                      }`}
                    >
                      {st}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Depot Inventory */}
      <section className="space-y-3">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <Boxes className="w-4 h-4 text-cyan-400" />
          Depot Resource Inventory (Live Stock & Reserved Allocations)
        </h3>
        <div className="grid lg:grid-cols-3 gap-4">
          {depots.map((depot) => (
            <div
              key={depot.id}
              className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs text-cyan-300">{depot.code}</span>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                    {depot.has_helipad ? "Helipad Ready" : "Ground Only"}
                  </span>
                </div>
                <h4 className="text-sm font-semibold text-white mt-1">{depot.name}</h4>
                <p className="text-[11px] text-slate-400">
                  Fleet: {depot.fleet_trucks} Trucks &middot; {depot.fleet_4x4} 4x4 &middot;{" "}
                  {depot.fleet_air} Air
                </p>
              </div>

              <div className="space-y-2">
                {depot.inventory_items.map((item) => {
                  const low = item.quantity_available <= item.reorder_threshold;
                  return (
                    <div
                      key={item.id}
                      className="p-2.5 rounded-lg bg-slate-950/70 border border-slate-800 text-xs flex items-center justify-between gap-2"
                    >
                      <div>
                        <div className="font-medium text-slate-200">
                          {item.resource_type}
                        </div>
                        <div className="text-[11px] text-slate-400 font-mono">
                          Avail:{" "}
                          <strong className={low ? "text-rose-400" : "text-emerald-300"}>
                            {item.quantity_available.toLocaleString()}
                          </strong>{" "}
                          {item.unit} &middot; Res: {item.quantity_reserved.toLocaleString()}
                        </div>
                      </div>
                      {canEdit && (
                        <div className="flex gap-1">
                          <button
                            type="button"
                            disabled={busyInvId === item.id}
                            onClick={async () => {
                              setBusyInvId(item.id);
                              try {
                                await onAdjustInventory(item.id, 500, "Manual emergency restock");
                              } finally {
                                setBusyInvId(null);
                              }
                            }}
                            className="px-2 py-1 rounded bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 font-mono cursor-pointer"
                            title="Restock +500"
                          >
                            +500
                          </button>
                          <button
                            type="button"
                            disabled={busyInvId === item.id || item.quantity_available < 100}
                            onClick={async () => {
                              setBusyInvId(item.id);
                              try {
                                await onAdjustInventory(item.id, -100, "Manual stock reconciliation");
                              } finally {
                                setBusyInvId(null);
                              }
                            }}
                            className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-slate-300 font-mono cursor-pointer"
                            title="Deduct 100"
                          >
                            -100
                          </button>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
