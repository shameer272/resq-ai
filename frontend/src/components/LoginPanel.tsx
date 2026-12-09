"use client";

import React, { useState } from "react";
import { AlertTriangle, Lock, ShieldAlert, ShieldCheck } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type { AuthSession } from "@/types/resq";

interface LoginPanelProps {
  onAuthenticated: (session: AuthSession) => void;
}

const DEMO_ACCOUNTS = [
  {
    role: "Incident Commander",
    username: "commander",
    password: "ResqCommander!2026",
    permissions: "Full control + Approve/Reject dispatches",
  },
  {
    role: "Logistics Operator",
    username: "operator",
    password: "ResqOperator!2026",
    permissions: "Run simulation, manage stock/delivery (cannot approve)",
  },
  {
    role: "Relief Observer",
    username: "observer",
    password: "ResqObserver!2026",
    permissions: "Read-only command view & audit logs",
  },
];

export function LoginPanel({ onAuthenticated }: LoginPanelProps) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const session = await api.login(username.trim(), password);
      onAuthenticated(session);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Unable to reach RESQ AI backend service.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid md:grid-cols-2 gap-6 bg-slate-900/90 border border-slate-800 rounded-2xl p-6 md:p-8 shadow-2xl">
        <div className="flex flex-col justify-between space-y-6">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-300 text-xs font-medium mb-4">
              <AlertTriangle className="w-3.5 h-3.5" />
              SIMULATED SCENARIO ENVIRONMENT
            </div>
            <div className="flex items-center gap-3 mb-3">
              <div className="w-10 h-10 rounded-xl bg-cyan-500/20 border border-cyan-400/40 flex items-center justify-center text-cyan-300">
                <ShieldAlert className="w-6 h-6" />
              </div>
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-white">RESQ AI</h1>
                <p className="text-xs text-slate-400">
                  Disaster Response & Supply Chain Command
                </p>
              </div>
            </div>
            <p className="text-sm text-slate-300 leading-relaxed">
              Multi-agent disaster logistics platform with deterministic risk scoring,
              corridor-aware routing, safety gating, and human-authorized dispatch
              approval.
            </p>
          </div>

          <div className="space-y-2.5">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Demo RBAC Accounts (Hackathon Demo Only &middot; Not for Production)
            </p>
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.username}
                type="button"
                onClick={() => {
                  setUsername(acc.username);
                  setPassword(acc.password);
                  setError(null);
                }}
                className="w-full text-left p-3 rounded-xl bg-slate-950/70 hover:bg-slate-800/80 border border-slate-800 hover:border-cyan-500/40 transition"
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-slate-100">{acc.role}</span>
                  <span className="text-xs font-mono text-cyan-400">{acc.username}</span>
                </div>
                <p className="text-xs text-slate-400 mt-0.5">{acc.permissions}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="bg-slate-950/80 border border-slate-800 rounded-xl p-6 flex flex-col justify-center">
          <div className="flex items-center gap-2 mb-5">
            <Lock className="w-4 h-4 text-cyan-400" />
            <h2 className="text-lg font-semibold text-white">Operator Sign In</h2>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="username"
                className="block text-xs font-medium text-slate-300 mb-1.5"
              >
                Username
              </label>
              <input
                id="username"
                type="text"
                required
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="commander"
                className="w-full px-3.5 py-2.5 rounded-lg bg-slate-900 border border-slate-700 text-slate-100 text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="block text-xs font-medium text-slate-300 mb-1.5"
              >
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="w-full px-3.5 py-2.5 rounded-lg bg-slate-900 border border-slate-700 text-slate-100 text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
              />
            </div>

            {error && (
              <div
                role="alert"
                className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/40 text-rose-200 text-xs"
              >
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 text-slate-950 font-semibold text-sm transition flex items-center justify-center gap-2 cursor-pointer"
            >
              <ShieldCheck className="w-4 h-4" />
              {loading ? "Authenticating..." : "Sign In to Command Center"}
            </button>
          </form>

          <p className="text-[11px] text-slate-400 mt-5 leading-relaxed">
            Protected by HttpOnly session cookies, CSRF validation, rate limiting,
            PBKDF2-SHA256 password hashing, and server-side RBAC.
          </p>
        </div>
      </div>
    </div>
  );
}
