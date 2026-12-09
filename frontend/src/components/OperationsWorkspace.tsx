"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  LogOut,
  Play,
  RefreshCw,
  ShieldAlert,
  Truck,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type {
  AffectedLocation,
  AgentRun,
  AuditLogEntry,
  AuthSession,
  Depot,
  Dispatch,
  RoadCorridor,
  ScenarioId,
  ScenarioInfo,
} from "@/types/resq";
import { SeverityBreakdownCard } from "./SeverityBreakdownCard";
import { DispatchesTab } from "./DispatchesTab";
import { ZonesInventoryTab } from "./ZonesInventoryTab";
import { AgentTraceTab, AuditTab } from "./AgentTraceAndAuditTabs";

const TacticalMap = dynamic(
  () => import("./TacticalMap").then((mod) => mod.TacticalMap),
  {
    ssr: false,
    loading: () => (
      <div className="h-[400px] rounded-xl border border-slate-800 bg-slate-900 flex items-center justify-center text-xs text-slate-400">
        Loading OpenStreetMap tactical view...
      </div>
    ),
  }
);

type TabKey = "overview" | "dispatches" | "zones" | "agents" | "audit";

export function OperationsWorkspace({
  session,
  onLogout,
}: {
  session: AuthSession;
  onLogout: () => void;
}) {
  const [tab, setTab] = useState<TabKey>("overview");
  const [locations, setLocations] = useState<AffectedLocation[]>([]);
  const [depots, setDepots] = useState<Depot[]>([]);
  const [corridors, setCorridors] = useState<RoadCorridor[]>([]);
  const [dispatches, setDispatches] = useState<Dispatch[]>([]);
  const [agentRuns, setAgentRuns] = useState<AgentRun[]>([]);
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [selectedScenarioId, setSelectedScenarioId] =
    useState<ScenarioId>("cyclone_kaveri");
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [selectedLocationId, setSelectedLocationId] = useState<number | null>(null);
  const [selectedDispatchId, setSelectedDispatchId] = useState<number | null>(null);

  const [loading, setLoading] = useState(true);
  const [simRunning, setSimRunning] = useState(false);
  const [busyDispatchId, setBusyDispatchId] = useState<number | null>(null);
  const [weatherMult, setWeatherMult] = useState(1.0);
  const [maxDispatches, setMaxDispatches] = useState(5);

  const [banner, setBanner] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  const notify = useCallback((type: "success" | "error", text: string) => {
    setBanner({ type, text });
  }, []);

  const fetchOperationalData = useCallback(async () => {
    try {
      const [locs, deps, corrs, disps, runs, scens, logs] = await Promise.all([
        api.getLocations(),
        api.getDepots(),
        api.getCorridors(),
        api.getDispatches(),
        api.getSimulationRuns(),
        api.getScenarios(),
        api.getAuditLogs({ limit: 100 }),
      ]);
      setLocations(locs);
      setDepots(deps);
      setCorridors(corrs);
      setDispatches(disps);
      setAgentRuns(runs);
      setScenarios(scens);
      setAuditLogs(logs);
      setSelectedLocationId((prev) => prev ?? locs[0]?.id ?? null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onLogout();
        return;
      }
      notify("error", err instanceof Error ? err.message : "Failed to load operational data");
    } finally {
      setLoading(false);
    }
  }, [notify, onLogout]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    await fetchOperationalData();
  }, [fetchOperationalData]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!cancelled) {
        await fetchOperationalData();
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [fetchOperationalData]);

  const canRunSim =
    session.user.role === "commander" || session.user.role === "operator";

  const selectedLocation = useMemo(
    () => locations.find((l) => l.id === selectedLocationId) || locations[0] || null,
    [locations, selectedLocationId]
  );

  const kpis = useMemo(() => {
    const critical = locations.filter((l) => l.severity_tier === "CRITICAL").length;
    const pending = dispatches.filter((d) => d.status === "PENDING_APPROVAL").length;
    const activeConvoys = dispatches.filter((d) =>
      ["APPROVED", "IN_TRANSIT", "DELAYED"].includes(d.status)
    ).length;
    const totalUnits = depots.reduce(
      (sum, d) =>
        sum + d.inventory_items.reduce((s, i) => s + i.quantity_available, 0),
      0
    );
    return { critical, pending, activeConvoys, totalUnits };
  }, [locations, dispatches, depots]);

  const activeScenarioName =
    agentRuns[0]?.scenario_name ||
    "Cyclone Kaveri — Coastal Delta Flood Response (Simulated)";

  async function handleRunSimulation() {
    setSimRunning(true);
    setBanner(null);
    try {
      const baseTitle = activeScenarioName.split(" — Weather x")[0];
      const run = await api.runSimulation({
        scenario_name: `${baseTitle} — Weather x${weatherMult.toFixed(1)}`,
        weather_severity_multiplier: weatherMult,
        max_dispatches: maxDispatches,
        replace_pending_proposals: true,
      });
      await loadAll();
      notify("success", run.summary);
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Simulation failed");
    } finally {
      setSimRunning(false);
    }
  }

  async function handleResetDemo(targetScenario: ScenarioId = selectedScenarioId) {
    setSimRunning(true);
    setBanner(null);
    try {
      const run = await api.resetDemo(targetScenario);
      setSelectedDispatchId(null);
      setSelectedLocationId(null);
      await loadAll();
      notify(
        "success",
        `Loaded simulated scenario: ${run.scenario_name}. ${run.summary}`
      );
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Scenario load failed");
    } finally {
      setSimRunning(false);
    }
  }

  async function handleApproveDispatch(
    dispatchId: number,
    decision: "APPROVE" | "REJECT",
    notes: string
  ) {
    setBusyDispatchId(dispatchId);
    try {
      const updated = await api.approveDispatch(dispatchId, decision, notes);
      await loadAll();
      notify(
        "success",
        `Dispatch ${updated.dispatch_code} ${updated.status} by ${session.user.username}.`
      );
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Approval action failed");
    } finally {
      setBusyDispatchId(null);
    }
  }

  async function handleUpdateDeliveryStatus(
    dispatchId: number,
    status: "IN_TRANSIT" | "DELAYED" | "DELIVERED" | "CANCELLED",
    checkpoint: string,
    notes: string
  ) {
    setBusyDispatchId(dispatchId);
    try {
      const updated = await api.updateDeliveryStatus(
        dispatchId,
        status,
        checkpoint,
        notes
      );
      await loadAll();
      notify("success", `Dispatch ${updated.dispatch_code} updated to ${updated.status}.`);
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Status update failed");
    } finally {
      setBusyDispatchId(null);
    }
  }

  async function handleCreateManualDispatch(payload: {
    depot_id: number;
    location_id: number;
    vehicle_type: "TRUCK" | "CONVOY_4X4" | "HELICOPTER";
    items: Array<{ resource_type: string; quantity: number }>;
    rationale: string;
  }) {
    try {
      const created = await api.createDispatch(payload);
      await loadAll();
      notify("success", `Created manual dispatch proposal ${created.dispatch_code}.`);
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Manual dispatch rejected");
      throw err;
    }
  }

  async function handleUpdateLocation(id: number, patch: Partial<AffectedLocation>) {
    try {
      const updated = await api.updateLocation(id, patch);
      await loadAll();
      notify(
        "success",
        `Updated ${updated.code}: Severity recalculated to ${updated.severity_score}/100 (${updated.severity_tier}).`
      );
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to update location");
    }
  }

  async function handleAdjustInventory(itemId: number, delta: number, reason: string) {
    try {
      await api.adjustInventory(itemId, delta, reason);
      await loadAll();
      notify("success", `Depot inventory adjusted (${delta > 0 ? `+${delta}` : delta}).`);
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Inventory adjustment failed");
    }
  }

  async function handleUpdateCorridor(
    corridorId: number,
    status: "OPEN" | "DEGRADED" | "BLOCKED",
    notes: string
  ) {
    try {
      const updated = await api.updateCorridorStatus(corridorId, status, notes);
      await loadAll();
      notify(
        "success",
        `Corridor ${updated.code} set to ${updated.status}. Re-run simulation to re-route convoys.`
      );
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Corridor update failed");
    }
  }

  async function handleCreateLocation(
    payload: Parameters<typeof api.createLocation>[0]
  ) {
    try {
      const created = await api.createLocation(payload);
      await loadAll();
      notify(
        "success",
        `Added simulated zone ${created.code} (Severity: ${created.severity_score}/100, ${created.severity_tier}).`
      );
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to create zone");
      throw err;
    }
  }

  async function handleGenerateBriefing(runId: number) {
    try {
      const updated = await api.generateRunBriefing(runId);
      setAgentRuns((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      const srcLabel =
        updated.briefing?.source === "gemini"
          ? "Google Gemini API"
          : "Deterministic Local Fallback";
      notify("success", `Briefing generated for Run #${runId} (${srcLabel}).`);
    } catch (err) {
      notify("error", err instanceof ApiError ? err.message : "Failed to generate briefing");
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[600] focus:px-3 focus:py-2 focus:rounded-lg focus:bg-cyan-400 focus:text-slate-950 focus:text-xs focus:font-semibold"
      >
        Skip to main content
      </a>
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur sticky top-0 z-[500]">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-cyan-500/20 border border-cyan-400/40 flex items-center justify-center text-cyan-300">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-white">RESQ AI</h1>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[10px] font-semibold">
                  <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                  SIMULATED: {activeScenarioName.replace(" (Simulated)", "")}
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                Autonomous Disaster Intelligence & Human-Approved Dispatch Command
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={loadAll}
              disabled={loading}
              aria-label="Refresh operational data"
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
              title="Refresh data"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            </button>
            <div className="text-right" data-testid="authenticated-user-identity">
              <div className="text-xs font-semibold text-white">
                {session.user?.full_name?.trim() ||
                  session.user?.username?.trim() ||
                  "Authenticated User"}
              </div>
              <div className="text-[11px] font-mono uppercase text-cyan-300">
                {session.user?.username?.trim() ? (
                  <>
                    <span className="text-slate-300 normal-case">
                      @{session.user.username.trim()}
                    </span>{" "}
                    &middot;{" "}
                  </>
                ) : null}
                <span>Role: {session.user?.role || "authenticated"}</span>
              </div>
            </div>
            <button
              type="button"
              onClick={async () => {
                try {
                  await api.logout();
                } catch {
                  // Always clear client session state even if server session already expired
                } finally {
                  onLogout();
                }
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" />
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main id="main-content" className="max-w-7xl w-full mx-auto px-4 py-5 space-y-5 flex-1">
        {/* Feedback Banner */}
        <div aria-live="polite">
          {banner && (
            <div
              role="status"
              className={`p-3 rounded-xl border text-xs flex items-center justify-between gap-2 ${
                banner.type === "success"
                  ? "bg-emerald-500/15 border-emerald-500/40 text-emerald-200"
                  : "bg-rose-500/15 border-rose-500/40 text-rose-200"
              }`}
            >
              <div className="flex items-center gap-2">
                {banner.type === "success" ? (
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                ) : (
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                )}
                <span>{banner.text}</span>
              </div>
              <button
                type="button"
                onClick={() => setBanner(null)}
                className="underline text-[11px] cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 rounded"
              >
                Dismiss
              </button>
            </div>
          )}
        </div>

        {/* KPI Strip */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Critical Severity Zones</div>
            <div className="text-2xl font-bold tabular-nums text-rose-400 mt-1">
              {kpis.critical}{" "}
              <span className="text-xs font-normal text-slate-400">
                / {locations.length} zones
              </span>
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Pending Human Approval</div>
            <div className="text-2xl font-bold tabular-nums text-amber-400 mt-1">
              {kpis.pending}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Active / In-Transit Convoys</div>
            <div className="text-2xl font-bold tabular-nums text-cyan-400 mt-1">
              {kpis.activeConvoys}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-400">Available Depot Units</div>
            <div className="text-2xl font-bold tabular-nums text-emerald-400 mt-1">
              {kpis.totalUnits.toLocaleString()}
            </div>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div
          role="tablist"
          aria-label="Command Center Sections"
          className="flex flex-wrap gap-2 border-b border-slate-800 pb-3"
        >
          {(
            [
              ["overview", "Command Overview & Map"],
              ["dispatches", `Dispatches & Tracking (${dispatches.length})`],
              ["zones", "Zones, Corridors & Inventory"],
              ["agents", `Agent Trace (${agentRuns.length})`],
              ["audit", `Audit History (${auditLogs.length})`],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              id={`tab-${key}`}
              role="tab"
              aria-selected={tab === key}
              aria-controls={`panel-${key}`}
              type="button"
              onClick={() => setTab(key)}
              className={`px-3.5 py-2 rounded-lg text-xs font-semibold transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 ${
                tab === key
                  ? "bg-cyan-500 text-slate-950"
                  : "bg-slate-900 text-slate-300 hover:bg-slate-800 border border-slate-800"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {loading && locations.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-400">
            Loading command center state from SQLite...
          </div>
        ) : (
          <>
            {tab === "overview" && (
              <div
                role="tabpanel"
                id="panel-overview"
                aria-labelledby="tab-overview"
                className="space-y-5"
              >
                {/* Simulation Orchestrator Bar */}
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2 text-sm font-semibold text-white">
                      <Bot className="w-4 h-4 text-cyan-400" />
                      Multi-Agent Disaster Orchestration Engine
                    </div>
                    <p className="text-xs text-slate-400">
                      Runs Weather &rarr; Risk Prioritisation &rarr; Supply &rarr; Route
                      Planning &rarr; Safety &rarr; Logistics agents deterministically.
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-xs">
                    <label className="flex items-center gap-2 text-slate-300">
                      Weather Intensity:
                      <select
                        value={weatherMult}
                        onChange={(e) => setWeatherMult(Number(e.target.value))}
                        disabled={!canRunSim || simRunning}
                        className="px-2 py-1.5 rounded bg-slate-950 border border-slate-700 text-slate-100"
                      >
                        <option value={0.8}>0.8x (Receding)</option>
                        <option value={1.0}>1.0x (Baseline Cyclone)</option>
                        <option value={1.3}>1.3x (Intensifying)</option>
                        <option value={1.6}>1.6x (Extreme Surge)</option>
                      </select>
                    </label>
                    <label className="flex items-center gap-2 text-slate-300">
                      Max Proposals:
                      <input
                        type="number"
                        min={1}
                        max={10}
                        value={maxDispatches}
                        onChange={(e) => setMaxDispatches(Number(e.target.value))}
                        disabled={!canRunSim || simRunning}
                        className="w-14 px-2 py-1.5 rounded bg-slate-950 border border-slate-700 text-slate-100"
                      />
                    </label>
                    <button
                      type="button"
                      disabled={!canRunSim || simRunning}
                      onClick={handleRunSimulation}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-40 text-slate-950 font-semibold cursor-pointer"
                    >
                      <Play className="w-3.5 h-3.5" />
                      {simRunning ? "Running Agents..." : "Run Agent Orchestration"}
                    </button>
                    {session.user.role === "commander" && (
                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          aria-label="Select simulated disaster scenario"
                          value={selectedScenarioId}
                          onChange={(e) =>
                            setSelectedScenarioId(e.target.value as ScenarioId)
                          }
                          disabled={simRunning}
                          className="px-2.5 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                        >
                          {scenarios.length > 0 ? (
                            scenarios.map((sc) => (
                              <option key={sc.id} value={sc.id}>
                                {sc.name.replace(" (Simulated)", "")}
                              </option>
                            ))
                          ) : (
                            <option value="cyclone_kaveri">
                              Cyclone Kaveri — Coastal Delta Flood Response
                            </option>
                          )}
                        </select>
                        <button
                          type="button"
                          disabled={simRunning}
                          onClick={() => handleResetDemo(selectedScenarioId)}
                          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 disabled:opacity-40 text-slate-200 font-medium cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                        >
                          <RefreshCw className="w-3.5 h-3.5" />
                          Load / Reset Scenario
                        </button>
                      </div>
                    )}
                  </div>
                </div>

                <div className="grid lg:grid-cols-12 gap-5">
                  <div className="lg:col-span-7 space-y-4">
                    <TacticalMap
                      locations={locations}
                      depots={depots}
                      corridors={corridors}
                      dispatches={dispatches}
                      selectedLocationId={selectedLocation?.id ?? null}
                      selectedDispatchId={selectedDispatchId}
                      onSelectLocation={(id) => setSelectedLocationId(id)}
                    />

                    {/* Quick pending proposals preview */}
                    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2.5">
                      <div className="flex items-center justify-between">
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
                          <Truck className="w-3.5 h-3.5 text-amber-400" />
                          Priority Queue Snapshot
                        </h3>
                        <button
                          type="button"
                          onClick={() => setTab("dispatches")}
                          className="text-xs text-cyan-400 hover:underline cursor-pointer"
                        >
                          Open Approval & Tracking &rarr;
                        </button>
                      </div>
                      {dispatches.slice(0, 4).map((d) => (
                        <button
                          key={d.id}
                          type="button"
                          onClick={() => setSelectedDispatchId(d.id)}
                          className={`w-full text-left p-2.5 rounded-lg border text-xs flex flex-wrap items-center justify-between gap-2 transition cursor-pointer ${
                            selectedDispatchId === d.id
                              ? "bg-slate-800 border-cyan-500/60"
                              : "bg-slate-950/60 border-slate-800 hover:border-slate-700"
                          }`}
                        >
                          <div>
                            <span className="font-mono font-semibold text-white">
                              {d.dispatch_code}
                            </span>{" "}
                            <span className="text-slate-300">
                              {d.depot_code} &rarr; {d.location_code} ({d.vehicle_type})
                            </span>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-slate-400">
                              {d.distance_km}km / {d.estimated_hours}h
                            </span>
                            <span className="px-2 py-0.5 rounded bg-slate-800 text-amber-300 text-[10px] font-semibold">
                              {d.status}
                            </span>
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="lg:col-span-5 space-y-4">
                    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                        Severity Ranking (Click Zone to Inspect)
                      </h3>
                      <div className="space-y-1.5">
                        {locations.map((loc, idx) => (
                          <button
                            key={loc.id}
                            type="button"
                            aria-pressed={selectedLocation?.id === loc.id}
                            onClick={() => setSelectedLocationId(loc.id)}
                            className={`w-full text-left px-3 py-2 rounded-lg border text-xs flex items-center justify-between transition cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 ${
                              selectedLocation?.id === loc.id
                                ? "bg-slate-800 border-cyan-500/60"
                                : "bg-slate-950/60 border-slate-800 hover:border-slate-700"
                            }`}
                          >
                            <div>
                              <span className="font-mono text-slate-400 mr-2">
                                #{idx + 1}
                              </span>
                              <span className="font-semibold text-slate-100">
                                {loc.name}
                              </span>
                              <span className="ml-2 text-[10px] font-mono text-slate-400">
                                {loc.access_mode}
                              </span>
                            </div>
                            <span
                              className={`font-mono font-bold px-2 py-0.5 rounded ${
                                loc.severity_tier === "CRITICAL"
                                  ? "bg-rose-500/20 text-rose-300"
                                  : loc.severity_tier === "HIGH"
                                  ? "bg-amber-500/20 text-amber-300"
                                  : "bg-slate-800 text-slate-200"
                              }`}
                            >
                              {loc.severity_score.toFixed(1)}
                            </span>
                          </button>
                        ))}
                      </div>
                    </div>

                    <SeverityBreakdownCard location={selectedLocation} />
                  </div>
                </div>
              </div>
            )}

            {tab === "dispatches" && (
              <div role="tabpanel" id="panel-dispatches" aria-labelledby="tab-dispatches">
                <DispatchesTab
                  dispatches={dispatches}
                  depots={depots}
                  locations={locations}
                  userRole={session.user.role}
                  busyId={busyDispatchId}
                  onHighlightDispatch={(id) => {
                    setSelectedDispatchId(id);
                    setTab("overview");
                  }}
                  onApprove={handleApproveDispatch}
                  onUpdateStatus={handleUpdateDeliveryStatus}
                  onCreateManual={handleCreateManualDispatch}
                />
              </div>
            )}

            {tab === "zones" && (
              <div role="tabpanel" id="panel-zones" aria-labelledby="tab-zones">
                <ZonesInventoryTab
                  locations={locations}
                  depots={depots}
                  corridors={corridors}
                  userRole={session.user.role}
                  onCreateLocation={handleCreateLocation}
                  onUpdateLocation={handleUpdateLocation}
                  onAdjustInventory={handleAdjustInventory}
                  onUpdateCorridor={handleUpdateCorridor}
                />
              </div>
            )}

            {tab === "agents" && (
              <div role="tabpanel" id="panel-agents" aria-labelledby="tab-agents">
                <AgentTraceTab
                  runs={agentRuns}
                  userRole={session.user.role}
                  onGenerateBriefing={handleGenerateBriefing}
                />
              </div>
            )}

            {tab === "audit" && (
              <div role="tabpanel" id="panel-audit" aria-labelledby="tab-audit">
                <AuditTab
                  logs={auditLogs}
                  onRefresh={async (filters) => {
                    const rows = await api.getAuditLogs({ ...filters, limit: 150 });
                    setAuditLogs(rows);
                  }}
                />
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
