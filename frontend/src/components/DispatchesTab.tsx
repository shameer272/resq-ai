"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  Clock,
  MapPin,
  Plus,
  ShieldAlert,
  Truck,
  XCircle,
} from "lucide-react";
import type { AffectedLocation, Depot, Dispatch, UserRole } from "@/types/resq";

interface DispatchesTabProps {
  dispatches: Dispatch[];
  depots: Depot[];
  locations: AffectedLocation[];
  userRole: UserRole;
  busyId: number | null;
  onHighlightDispatch: (dispatchId: number) => void;
  onApprove: (dispatchId: number, decision: "APPROVE" | "REJECT", notes: string) => Promise<void>;
  onUpdateStatus: (
    dispatchId: number,
    status: "IN_TRANSIT" | "DELAYED" | "DELIVERED" | "CANCELLED",
    checkpoint: string,
    notes: string
  ) => Promise<void>;
  onCreateManual: (payload: {
    depot_id: number;
    location_id: number;
    vehicle_type: "TRUCK" | "CONVOY_4X4" | "HELICOPTER";
    items: Array<{ resource_type: string; quantity: number }>;
    rationale: string;
  }) => Promise<void>;
}

const STATUS_BADGE: Record<string, string> = {
  PENDING_APPROVAL: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  APPROVED: "bg-cyan-500/20 text-cyan-300 border-cyan-500/40",
  IN_TRANSIT: "bg-sky-500/20 text-sky-300 border-sky-500/40",
  DELAYED: "bg-orange-500/20 text-orange-300 border-orange-500/40",
  DELIVERED: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  REJECTED: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  CANCELLED: "bg-slate-700 text-slate-300 border-slate-600",
};

export function DispatchesTab({
  dispatches,
  depots,
  locations,
  userRole,
  busyId,
  onHighlightDispatch,
  onApprove,
  onUpdateStatus,
  onCreateManual,
}: DispatchesTabProps) {
  const [filter, setFilter] = useState<"ALL" | "PENDING" | "ACTIVE" | "HISTORY">("ALL");
  const [notesById, setNotesById] = useState<Record<number, string>>({});
  const [checkpointById, setCheckpointById] = useState<Record<number, string>>({});
  const [showCreate, setShowCreate] = useState(false);

  // Manual creation form state
  const [depotId, setDepotId] = useState<number>(depots[0]?.id || 1);
  const [locationId, setLocationId] = useState<number>(locations[0]?.id || 1);
  const [vehicleType, setVehicleType] = useState<"TRUCK" | "CONVOY_4X4" | "HELICOPTER">("CONVOY_4X4");
  const [waterQty, setWaterQty] = useState(1000);
  const [medQty, setMedQty] = useState(25);
  const [rationale, setRationale] = useState("Targeted relief convoy requested by command desk.");
  const [creating, setCreating] = useState(false);

  const canMutate = userRole === "commander" || userRole === "operator";
  const canApprove = userRole === "commander";

  const filtered = dispatches.filter((d) => {
    if (filter === "PENDING") return d.status === "PENDING_APPROVAL";
    if (filter === "ACTIVE") return ["APPROVED", "IN_TRANSIT", "DELAYED"].includes(d.status);
    if (filter === "HISTORY") return ["DELIVERED", "REJECTED", "CANCELLED"].includes(d.status);
    return true;
  });

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    const items: Array<{ resource_type: string; quantity: number }> = [];
    if (waterQty > 0) items.push({ resource_type: "water_liters", quantity: waterQty });
    if (medQty > 0) items.push({ resource_type: "medical_kits", quantity: medQty });
    if (items.length === 0) return;

    setCreating(true);
    try {
      await onCreateManual({
        depot_id: depotId,
        location_id: locationId,
        vehicle_type: vehicleType,
        items,
        rationale,
      });
      setShowCreate(false);
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["ALL", `All (${dispatches.length})`],
              [
                "PENDING",
                `Pending Approval (${dispatches.filter((d) => d.status === "PENDING_APPROVAL").length})`,
              ],
              [
                "ACTIVE",
                `Active Tracking (${dispatches.filter((d) => ["APPROVED", "IN_TRANSIT", "DELAYED"].includes(d.status)).length})`,
              ],
              [
                "HISTORY",
                `Completed / Closed (${dispatches.filter((d) => ["DELIVERED", "REJECTED", "CANCELLED"].includes(d.status)).length})`,
              ],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              aria-pressed={filter === key}
              onClick={() => setFilter(key)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 ${
                filter === key
                  ? "bg-cyan-500/20 border-cyan-500/50 text-cyan-200"
                  : "bg-slate-900 border-slate-800 text-slate-400 hover:text-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {canMutate && (
          <button
            type="button"
            onClick={() => setShowCreate((s) => !s)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs font-medium text-slate-100 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5 text-cyan-400" />
            New Manual Dispatch
          </button>
        )}
      </div>

      {!canApprove && (
        <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-300 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
          Signed in as <strong className="uppercase text-amber-300">{userRole}</strong>.
          Only an Incident <strong className="text-white">Commander</strong> can approve or
          reject pending dispatches (enforced server-side).
        </div>
      )}

      {showCreate && canMutate && (
        <form
          onSubmit={handleCreate}
          className="bg-slate-900 border border-cyan-500/40 rounded-xl p-4 space-y-3"
        >
          <div className="flex items-center justify-between">
            <h4 className="text-sm font-semibold text-white">
              Create Manual Dispatch Proposal
            </h4>
            <button
              type="button"
              onClick={() => setShowCreate(false)}
              className="text-xs text-slate-400 hover:text-white cursor-pointer"
            >
              Close
            </button>
          </div>
          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <div>
              <label htmlFor="manual-depot" className="block text-slate-300 mb-1">
                Origin Depot
              </label>
              <select
                id="manual-depot"
                value={depotId}
                onChange={(e) => setDepotId(Number(e.target.value))}
                className="w-full px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              >
                {depots.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="manual-location" className="block text-slate-300 mb-1">
                Destination Zone
              </label>
              <select
                id="manual-location"
                value={locationId}
                onChange={(e) => setLocationId(Number(e.target.value))}
                className="w-full px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              >
                {locations.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.code} — {l.name} ({l.access_mode})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="manual-vehicle" className="block text-slate-300 mb-1">
                Vehicle Mode
              </label>
              <select
                id="manual-vehicle"
                value={vehicleType}
                onChange={(e) =>
                  setVehicleType(e.target.value as "TRUCK" | "CONVOY_4X4" | "HELICOPTER")
                }
                className="w-full px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              >
                <option value="TRUCK">Heavy Truck</option>
                <option value="CONVOY_4X4">High-Clearance 4x4</option>
                <option value="HELICOPTER">Helicopter Airlift</option>
              </select>
            </div>
          </div>
          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <div>
              <label htmlFor="manual-water" className="block text-slate-300 mb-1">
                Water (liters)
              </label>
              <input
                id="manual-water"
                type="number"
                min={0}
                max={5000}
                value={waterQty}
                onChange={(e) => setWaterQty(Number(e.target.value))}
                className="w-full px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              />
            </div>
            <div>
              <label htmlFor="manual-med" className="block text-slate-300 mb-1">
                Medical Kits
              </label>
              <input
                id="manual-med"
                type="number"
                min={0}
                max={300}
                value={medQty}
                onChange={(e) => setMedQty(Number(e.target.value))}
                className="w-full px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              />
            </div>
            <div>
              <label htmlFor="manual-rationale" className="block text-slate-300 mb-1">
                Operational Rationale
              </label>
              <input
                id="manual-rationale"
                type="text"
                required
                minLength={5}
                value={rationale}
                onChange={(e) => setRationale(e.target.value)}
                className="w-full px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={creating}
            className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 text-xs font-semibold cursor-pointer"
          >
            {creating ? "Validating Safety & Submitting..." : "Submit Proposal for Commander Approval"}
          </button>
        </form>
      )}

      {filtered.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 text-center text-sm text-slate-400">
          No dispatches match this filter. Run the multi-agent simulation to generate
          fresh proposals.
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((d) => {
            const isBusy = busyId === d.id;
            const noteVal = notesById[d.id] ?? "";
            const checkpointVal =
              checkpointById[d.id] ?? `${d.location_name} Staging Gate`;

            return (
              <div
                key={d.id}
                className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-white">
                        {d.dispatch_code}
                      </span>
                      <span
                        className={`text-[11px] px-2 py-0.5 rounded border font-medium ${
                          STATUS_BADGE[d.status] || ""
                        }`}
                      >
                        {d.status}
                      </span>
                      <span
                        className={`text-[11px] px-2 py-0.5 rounded font-medium ${
                          d.safety_status === "PASS"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : d.safety_status === "CAUTION"
                            ? "bg-amber-500/15 text-amber-300"
                            : "bg-rose-500/15 text-rose-300"
                        }`}
                      >
                        SAFETY: {d.safety_status}
                      </span>
                      <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                        {d.vehicle_type}
                      </span>
                    </div>
                    <div className="text-sm font-semibold text-slate-100 flex items-center gap-2">
                      <Truck className="w-4 h-4 text-cyan-400" />
                      {d.depot_code} &rarr; {d.location_code} ({d.location_name})
                    </div>
                    <p className="text-xs text-slate-400">
                      Route: <span className="font-mono text-slate-300">{d.route_summary}</span>{" "}
                      &middot; {d.distance_km} km &middot; ~{d.estimated_hours}h &middot; Route Risk{" "}
                      {d.route_risk_score}/100
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => onHighlightDispatch(d.id)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-cyan-300 cursor-pointer"
                  >
                    <MapPin className="w-3.5 h-3.5" />
                    Show Route on Map
                  </button>
                </div>

                <p className="text-xs text-slate-300 bg-slate-950/60 border border-slate-800/80 rounded-lg p-2.5">
                  {d.rationale}
                  <span className="block text-slate-400 mt-1">
                    Safety Assessment: {d.safety_notes}
                  </span>
                </p>

                <div className="flex flex-wrap gap-2">
                  {d.items.map((item) => (
                    <span
                      key={item.id}
                      className="text-xs px-2.5 py-1 rounded-md bg-slate-950 border border-slate-800 text-slate-200 font-mono"
                    >
                      {item.resource_type}:{" "}
                      <strong className="text-cyan-300">
                        {item.quantity.toLocaleString()}
                      </strong>{" "}
                      {item.unit}
                    </span>
                  ))}
                </div>

                {/* Commander Approval Actions */}
                {d.status === "PENDING_APPROVAL" && (
                  <div className="pt-2 border-t border-slate-800 flex flex-wrap items-center gap-2">
                    <input
                      type="text"
                      aria-label={`Approval or rejection note for ${d.dispatch_code}`}
                      placeholder="Approval / rejection note (min 3 chars)"
                      value={noteVal}
                      onChange={(e) =>
                        setNotesById((prev) => ({ ...prev, [d.id]: e.target.value }))
                      }
                      disabled={!canApprove || isBusy}
                      className="flex-1 min-w-[220px] px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                    />
                    <button
                      type="button"
                      disabled={!canApprove || isBusy}
                      onClick={() =>
                        onApprove(
                          d.id,
                          "APPROVE",
                          noteVal.trim() || "Commander approved relief dispatch."
                        )
                      }
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-slate-950 text-xs font-semibold cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Approve & Reserve Stock
                    </button>
                    <button
                      type="button"
                      disabled={!canApprove || isBusy}
                      onClick={() =>
                        onApprove(
                          d.id,
                          "REJECT",
                          noteVal.trim() || "Rejected by incident commander."
                        )
                      }
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 disabled:opacity-40 text-rose-200 text-xs font-semibold cursor-pointer"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      Reject
                    </button>
                  </div>
                )}

                {/* Delivery Tracking Controls */}
                {["APPROVED", "IN_TRANSIT", "DELAYED"].includes(d.status) && canMutate && (
                  <div className="pt-2 border-t border-slate-800 flex flex-wrap items-center gap-2">
                    <input
                      type="text"
                      aria-label={`Checkpoint location for ${d.dispatch_code}`}
                      placeholder="Checkpoint location"
                      value={checkpointVal}
                      onChange={(e) =>
                        setCheckpointById((prev) => ({
                          ...prev,
                          [d.id]: e.target.value,
                        }))
                      }
                      disabled={isBusy}
                      className="flex-1 min-w-[200px] px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                    />
                    {(d.status === "APPROVED" || d.status === "DELAYED") && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() =>
                          onUpdateStatus(
                            d.id,
                            "IN_TRANSIT",
                            checkpointVal,
                            "Convoy moving along assigned corridor."
                          )
                        }
                        className="px-3 py-1.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-semibold cursor-pointer"
                      >
                        Mark In Transit
                      </button>
                    )}
                    {d.status === "IN_TRANSIT" && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() =>
                          onUpdateStatus(
                            d.id,
                            "DELAYED",
                            checkpointVal,
                            "Weather or congestion delay logged."
                          )
                        }
                        className="px-3 py-1.5 rounded-lg bg-orange-500/20 hover:bg-orange-500/30 border border-orange-500/40 text-orange-200 text-xs font-semibold cursor-pointer"
                      >
                        Flag Delayed
                      </button>
                    )}
                    {["IN_TRANSIT", "DELAYED"].includes(d.status) && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() =>
                          onUpdateStatus(
                            d.id,
                            "DELIVERED",
                            `${d.location_name} Relief Drop`,
                            "Cargo verified & handed over to local relief team."
                          )
                        }
                        className="px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer"
                      >
                        Confirm Delivered
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() =>
                        onUpdateStatus(
                          d.id,
                          "CANCELLED",
                          checkpointVal,
                          "Dispatch cancelled; reserved stock returned."
                        )
                      }
                      className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs cursor-pointer"
                    >
                      Cancel
                    </button>
                  </div>
                )}

                {/* Delivery Event Timeline */}
                {d.events.length > 0 && (
                  <div className="pt-2 border-t border-slate-800/70 space-y-1.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1">
                      <Clock className="w-3 h-3" /> Delivery Checkpoint Log
                    </div>
                    <div className="space-y-1">
                      {d.events.map((ev) => (
                        <div
                          key={ev.id}
                          className="text-[11px] text-slate-300 flex flex-wrap justify-between gap-2 bg-slate-950/50 px-2.5 py-1.5 rounded"
                        >
                          <span>
                            <strong className="text-cyan-300">{ev.status}</strong> &middot;{" "}
                            {ev.checkpoint} — {ev.notes}
                          </span>
                          <span className="text-slate-400 font-mono">
                            {ev.recorded_by} &middot;{" "}
                            {new Date(ev.created_at).toLocaleTimeString()}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
