"use client";

import React, { useState } from "react";
import { Bot, FileText, Search, Sparkles } from "lucide-react";
import type { AgentRun, AuditLogEntry, UserRole } from "@/types/resq";

export function AgentTraceTab({
  runs,
  userRole,
  onGenerateBriefing,
}: {
  runs: AgentRun[];
  userRole: UserRole;
  onGenerateBriefing: (runId: number) => Promise<void>;
}) {
  const [busyRunId, setBusyRunId] = useState<number | null>(null);
  const canGenerate = userRole === "commander" || userRole === "operator";

  if (runs.length === 0) {
    return (
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-8 text-center text-sm text-slate-400">
        No simulation runs recorded yet.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {runs.map((run) => (
        <div
          key={run.id}
          className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="flex items-center gap-2">
                <Bot className="w-4 h-4 text-cyan-400" />
                <span className="text-sm font-semibold text-white">
                  Run #{run.id}: {run.scenario_name}
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30">
                  SIMULATED
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Triggered by <strong>{run.triggered_by_username}</strong> &middot;{" "}
                {run.locations_evaluated} locations evaluated &middot;{" "}
                {run.dispatches_proposed} dispatches proposed &middot; {run.duration_ms} ms
              </p>
            </div>
            <div className="flex items-center gap-3">
              {canGenerate && (
                <button
                  type="button"
                  disabled={busyRunId === run.id}
                  onClick={async () => {
                    setBusyRunId(run.id);
                    try {
                      await onGenerateBriefing(run.id);
                    } finally {
                      setBusyRunId(null);
                    }
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-500/20 hover:bg-indigo-500/30 border border-indigo-400/40 text-indigo-200 text-xs font-medium cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 disabled:opacity-50"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  {busyRunId === run.id
                    ? "Generating Briefing..."
                    : run.briefing
                    ? "Regenerate AI Briefing"
                    : "Generate Grounded Briefing"}
                </button>
              )}
              <span className="text-xs font-mono text-slate-400">
                {new Date(run.created_at).toLocaleString()}
              </span>
            </div>
          </div>

          <p className="text-xs text-slate-200 bg-slate-950/70 border border-slate-800 rounded-lg p-3">
            {run.summary}
          </p>

          {run.briefing && (
            <div className="bg-slate-950 border border-indigo-500/40 rounded-xl p-4 space-y-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-indigo-300 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  Evidence-Grounded Commander Briefing
                </span>
                <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-slate-900 border border-slate-700 text-slate-300">
                  Source:{" "}
                  {run.briefing.source === "gemini"
                    ? `Google Gemini (${run.briefing.model})`
                    : `Deterministic Fallback (${run.briefing.model})`}
                </span>
              </div>
              <p className="text-slate-100 leading-relaxed">
                {run.briefing.executive_summary}
              </p>
              {run.briefing.fallback_reason && (
                <p className="text-[11px] text-amber-300">
                  Note: {run.briefing.fallback_reason}
                </p>
              )}
              <div className="grid md:grid-cols-3 gap-3 pt-1">
                <div>
                  <div className="font-semibold text-cyan-300 mb-1">Priority Actions</div>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {run.briefing.priority_actions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-semibold text-amber-300 mb-1">Supply Shortages</div>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {run.briefing.supply_shortage_alerts.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="font-semibold text-rose-300 mb-1">Corridor Risks</div>
                  <ul className="list-disc pl-4 space-y-1 text-slate-300">
                    {run.briefing.corridor_risks.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          <div className="grid md:grid-cols-2 gap-3">
            {(run.trace?.agents || []).map((step) => (
              <div
                key={step.step}
                className="bg-slate-950 border border-slate-800 rounded-lg p-3 space-y-2"
              >
                <div className="text-xs font-semibold text-cyan-300">
                  Step {step.step}: {step.agent}
                </div>
                <pre
                  tabIndex={0}
                  role="region"
                  aria-label={`Step ${step.step}: ${step.agent} output`}
                  className="text-[11px] font-mono text-slate-300 overflow-x-auto max-h-56 whitespace-pre-wrap rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                >
                  {JSON.stringify(step.output, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export function AuditTab({
  logs,
  onRefresh,
}: {
  logs: AuditLogEntry[];
  onRefresh: (filters: { action?: string; status?: string }) => Promise<void>;
}) {
  const [actionFilter, setActionFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(false);

  async function applyFilter(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      await onRefresh({
        action: actionFilter.trim() || undefined,
        status: statusFilter || undefined,
      });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
          <FileText className="w-4 h-4 text-cyan-400" />
          Immutable Security & Operations Audit Log
        </h3>

        <form onSubmit={applyFilter} className="flex flex-wrap gap-2 text-xs">
          <input
            type="text"
            aria-label="Filter audit logs by action"
            placeholder="Filter action (e.g. DISPATCH)"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          />
          <select
            aria-label="Filter audit logs by outcome status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          >
            <option value="">All Outcomes</option>
            <option value="SUCCESS">SUCCESS</option>
            <option value="DENIED">DENIED</option>
            <option value="FAILED">FAILED</option>
          </select>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-100 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          >
            <Search className="w-3.5 h-3.5" />
            {loading ? "Loading..." : "Filter"}
          </button>
        </form>
      </div>

      {logs.length === 0 ? (
        <div className="p-6 text-center text-xs text-slate-400">
          No audit entries match your filter.
        </div>
      ) : (
        <div
          tabIndex={0}
          role="region"
          aria-label="Immutable security and operations audit log table"
          className="overflow-x-auto rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
        >
          <table className="w-full text-left text-xs">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Resource</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {logs.map((entry) => (
                <tr key={entry.id} className="hover:bg-slate-800/30">
                  <td className="py-2 pr-3 font-mono text-[11px] text-slate-400 whitespace-nowrap">
                    {new Date(entry.created_at).toLocaleString()}
                  </td>
                  <td className="py-2 pr-3">
                    <span className="font-medium text-slate-200">{entry.actor_username}</span>{" "}
                    <span className="text-[10px] text-slate-400">({entry.actor_role})</span>
                  </td>
                  <td className="py-2 pr-3 font-mono text-cyan-300">{entry.action}</td>
                  <td className="py-2 pr-3 font-mono text-[11px] text-slate-300">
                    {entry.resource_type}
                    {entry.resource_id ? `:${entry.resource_id}` : ""}
                  </td>
                  <td className="py-2 pr-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                        entry.status === "SUCCESS"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : entry.status === "DENIED"
                          ? "bg-amber-500/20 text-amber-300"
                          : "bg-rose-500/20 text-rose-300"
                      }`}
                    >
                      {entry.status}
                    </span>
                  </td>
                  <td className="py-2 font-mono text-[11px] text-slate-400 max-w-md truncate">
                    {JSON.stringify(entry.details)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
