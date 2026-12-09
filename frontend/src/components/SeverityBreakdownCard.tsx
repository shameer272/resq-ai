"use client";

import React from "react";
import { Activity, Droplets, HeartPulse, Home, Wind } from "lucide-react";
import type { AffectedLocation } from "@/types/resq";

const FACTOR_LABELS: Record<string, string> = {
  affected_population_ratio: "Affected Population %",
  vulnerable_ratio: "Vulnerable Ratio",
  medical_urgency: "Medical Urgency",
  infrastructure_damage: "Infrastructure Damage",
  shelter_deficit: "Shelter Deficit",
  weather_hazard: "Weather Hazard",
  resupply_lag: "Hours Since Resupply",
  demand_pressure: "Unmet Supply Demand",
};

export function SeverityBreakdownCard({
  location,
}: {
  location: AffectedLocation | null;
}) {
  if (!location) {
    return (
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 text-sm text-slate-400">
        Select an affected zone from the map or priority list to inspect its
        deterministic severity score breakdown.
      </div>
    );
  }

  const weights = location.severity_breakdown?.weights || {};
  const contributions = location.severity_breakdown?.contributions || {};

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-cyan-300">
              {location.code}
            </span>
            <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">
              {location.access_mode}
            </span>
          </div>
          <h3 className="text-base font-semibold text-white mt-1.5">
            {location.name}
          </h3>
          <p className="text-xs text-slate-400">
            {location.district} &middot;{" "}
            {location.population_affected.toLocaleString()} /{" "}
            {location.population_total.toLocaleString()} affected
          </p>
        </div>

        <div className="text-right">
          <div className="text-2xl font-bold text-white">
            {location.severity_score.toFixed(1)}
            <span className="text-xs font-normal text-slate-400"> / 100</span>
          </div>
          <span
            className={`inline-block text-[11px] font-semibold px-2 py-0.5 rounded ${
              location.severity_tier === "CRITICAL"
                ? "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                : location.severity_tier === "HIGH"
                ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                : location.severity_tier === "MODERATE"
                ? "bg-yellow-500/20 text-yellow-300 border border-yellow-500/30"
                : "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
            }`}
          >
            {location.severity_tier} &middot; {location.status}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
        <div className="p-2.5 rounded-lg bg-slate-950/70 border border-slate-800">
          <div className="flex items-center gap-1 text-slate-400">
            <Droplets className="w-3.5 h-3.5 text-sky-400" /> Flood
          </div>
          <div className="font-semibold text-slate-100 mt-0.5">
            {location.flood_depth_m} m
          </div>
        </div>
        <div className="p-2.5 rounded-lg bg-slate-950/70 border border-slate-800">
          <div className="flex items-center gap-1 text-slate-400">
            <Wind className="w-3.5 h-3.5 text-cyan-400" /> Wind
          </div>
          <div className="font-semibold text-slate-100 mt-0.5">
            {location.wind_kph} km/h
          </div>
        </div>
        <div className="p-2.5 rounded-lg bg-slate-950/70 border border-slate-800">
          <div className="flex items-center gap-1 text-slate-400">
            <HeartPulse className="w-3.5 h-3.5 text-rose-400" /> Med Need
          </div>
          <div className="font-semibold text-slate-100 mt-0.5">
            {location.demand_medical_kits} kits
          </div>
        </div>
        <div className="p-2.5 rounded-lg bg-slate-950/70 border border-slate-800">
          <div className="flex items-center gap-1 text-slate-400">
            <Home className="w-3.5 h-3.5 text-amber-400" /> Water Need
          </div>
          <div className="font-semibold text-slate-100 mt-0.5">
            {location.demand_water_liters.toLocaleString()} L
          </div>
        </div>
      </div>

      <div className="space-y-2 pt-1">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-300">
          <Activity className="w-3.5 h-3.5 text-cyan-400" />
          Explainable Severity Score Breakdown
        </div>
        {Object.entries(weights).map(([key, weight]) => {
          const contrib = contributions[key] ?? 0;
          const pct = weight > 0 ? Math.min(100, (contrib / weight) * 100) : 0;
          return (
            <div key={key} className="space-y-1">
              <div className="flex justify-between text-[11px]">
                <span className="text-slate-300">
                  {FACTOR_LABELS[key] || key}
                </span>
                <span className="font-mono text-slate-400">
                  {contrib.toFixed(1)} / {weight} pts
                </span>
              </div>
              <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-cyan-400 rounded-full"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
