"use client";

import React, { useEffect, useRef } from "react";
import L from "leaflet";
import type { AffectedLocation, Depot, Dispatch, RoadCorridor } from "@/types/resq";

interface TacticalMapProps {
  locations: AffectedLocation[];
  depots: Depot[];
  corridors: RoadCorridor[];
  dispatches: Dispatch[];
  selectedLocationId: number | null;
  selectedDispatchId: number | null;
  onSelectLocation: (id: number) => void;
}

const TIER_COLORS: Record<string, string> = {
  CRITICAL: "#f43f5e",
  HIGH: "#f59e0b",
  MODERATE: "#eab308",
  LOW: "#10b981",
};

const CORRIDOR_STYLE: Record<string, { color: string; dashArray?: string; weight: number }> = {
  OPEN: { color: "#475569", weight: 3 },
  DEGRADED: { color: "#f59e0b", dashArray: "6 6", weight: 3 },
  BLOCKED: { color: "#ef4444", dashArray: "4 6", weight: 3.5 },
};

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function TacticalMap({
  locations,
  depots,
  corridors,
  dispatches,
  selectedLocationId,
  selectedDispatchId,
  onSelectLocation,
}: TacticalMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [11.65, 79.68],
      zoom: 10,
      zoomControl: true,
    });

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors | SIMULATED TELEMETRY",
      maxZoom: 18,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const group = layerGroupRef.current;
    const map = mapRef.current;
    if (!group || !map) return;

    group.clearLayers();

    // 1. Corridors
    for (const corr of corridors) {
      if (!corr.waypoints || corr.waypoints.length < 2) continue;
      const st = CORRIDOR_STYLE[corr.status] || CORRIDOR_STYLE.OPEN;
      const line = L.polyline(corr.waypoints, {
        color: st.color,
        dashArray: st.dashArray,
        weight: st.weight,
        opacity: 0.75,
      });
      line.bindPopup(
        `<div style="font-size:12px;">
          <strong>${escapeHtml(corr.code)}: ${escapeHtml(corr.name)}</strong><br/>
          Status: <b>${escapeHtml(corr.status)}</b> | ${corr.distance_km} km<br/>
          ${escapeHtml(corr.notes)}
        </div>`
      );
      line.addTo(group);
    }

    // 2. Highlighted / Active Dispatch Routes
    const activeRoutes = dispatches.filter(
      (d) =>
        d.id === selectedDispatchId ||
        d.status === "IN_TRANSIT" ||
        d.status === "APPROVED"
    );

    for (const d of activeRoutes) {
      if (!d.route_coords || d.route_coords.length < 2) continue;
      const isSelected = d.id === selectedDispatchId;
      const isAir = d.vehicle_type === "HELICOPTER";
      const line = L.polyline(d.route_coords, {
        color: isSelected ? "#38bdf8" : isAir ? "#a855f7" : "#22d3ee",
        weight: isSelected ? 5 : 3.5,
        dashArray: isAir ? "8 6" : undefined,
        opacity: isSelected ? 0.98 : 0.8,
      });
      line.bindPopup(
        `<div style="font-size:12px;">
          <strong>${escapeHtml(d.dispatch_code)}</strong> (${escapeHtml(d.status)})<br/>
          ${escapeHtml(d.depot_code)} &rarr; ${escapeHtml(d.location_code)} via <b>${escapeHtml(d.vehicle_type)}</b><br/>
          ${d.distance_km} km | ~${d.estimated_hours}h | Safety: ${escapeHtml(d.safety_status)}
        </div>`
      );
      line.addTo(group);
    }

    // 3. Depots
    for (const depot of depots) {
      const marker = L.circleMarker([depot.latitude, depot.longitude], {
        radius: 9,
        color: "#e0f2fe",
        weight: 2,
        fillColor: "#0284c7",
        fillOpacity: 0.95,
      });
      marker.bindPopup(
        `<div style="font-size:12px;">
          <strong>DEPOT ${escapeHtml(depot.code)}</strong><br/>
          ${escapeHtml(depot.name)}<br/>
          Fleet: ${depot.fleet_trucks} Trucks, ${depot.fleet_4x4} 4x4, ${depot.fleet_air} Air<br/>
          Helipad: ${depot.has_helipad ? "Yes" : "No"}
        </div>`
      );
      marker.addTo(group);
    }

    // 4. Affected Locations
    for (const loc of locations) {
      const color = TIER_COLORS[loc.severity_tier] || "#94a3b8";
      const isSelected = loc.id === selectedLocationId;
      const marker = L.circleMarker([loc.latitude, loc.longitude], {
        radius: isSelected ? 13 : 10,
        color: isSelected ? "#ffffff" : "#0f172a",
        weight: isSelected ? 3 : 2,
        fillColor: color,
        fillOpacity: 0.9,
      });
      marker.on("click", () => onSelectLocation(loc.id));
      marker.bindPopup(
        `<div style="font-size:12px;">
          <strong>${escapeHtml(loc.code)}: ${escapeHtml(loc.name)}</strong><br/>
          Severity: <b>${loc.severity_score}/100 (${escapeHtml(loc.severity_tier)})</b><br/>
          Affected: ${loc.population_affected.toLocaleString()} | Access: ${escapeHtml(loc.access_mode)}<br/>
          Flood: ${loc.flood_depth_m}m | Wind: ${loc.wind_kph} km/h
        </div>`
      );
      marker.addTo(group);
    }
  }, [locations, depots, corridors, dispatches, selectedLocationId, selectedDispatchId, onSelectLocation]);

  return (
    <div
      role="region"
      aria-label="Interactive tactical disaster map showing simulated affected zones, depots, corridors, and dispatch routes"
      className="relative w-full h-[380px] md:h-[430px] rounded-xl overflow-hidden border border-slate-800 bg-slate-900"
    >
      <div ref={containerRef} className="w-full h-full z-0" />
      <div className="absolute top-3 right-3 z-[400] bg-slate-950/90 backdrop-blur border border-slate-700 rounded-lg px-3 py-2 text-[11px] space-y-1">
        <div className="font-semibold text-amber-300">SIMULATED TACTICAL MAP</div>
        <div className="flex flex-wrap gap-2.5 text-slate-300">
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-rose-500 inline-block" /> Critical
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-500 inline-block" /> High
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2.5 h-2.5 rounded-full bg-sky-500 inline-block" /> Depot
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-3 h-0.5 bg-red-500 inline-block" /> Blocked Road
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-3 h-0.5 bg-cyan-400 inline-block" /> Dispatch Route
          </span>
        </div>
      </div>
    </div>
  );
}
