import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx

from app.config import get_settings


def _sanitize_run_payload(trace: Dict[str, Any], scenario_name: str, summary: str) -> Dict[str, Any]:
    """Extracts strictly non-PII, simulated operational metrics for external summarization."""
    agents = trace.get("agents") or []
    weather_out = next((a["output"] for a in agents if a.get("agent") == "WeatherAgent"), {})
    risk_out = next((a["output"] for a in agents if a.get("agent") == "RiskPrioritisationAgent"), {})
    supply_out = next((a["output"] for a in agents if a.get("agent") == "SupplyAgent"), {})
    logistics_out = next(
        (a["output"] for a in agents if "LogisticsAgent" in str(a.get("agent", ""))),
        {},
    )

    return {
        "is_simulated": True,
        "scenario_name": scenario_name,
        "run_summary": summary,
        "weather_multiplier": weather_out.get("multiplier", 1.0),
        "high_hazard_zones": weather_out.get("high_hazard_zones", []),
        "blocked_corridors": weather_out.get("blocked_corridors", []),
        "degraded_corridors": weather_out.get("degraded_corridors", []),
        "priority_ranking": (risk_out.get("ranking") or [])[:6],
        "supply_required": supply_out.get("required_supplies", {}),
        "supply_available": supply_out.get("available_supplies", {}),
        "supply_allocated_in_wave": supply_out.get("allocated_in_proposals", {}),
        "remaining_shortages_after_wave": supply_out.get("remaining_shortages_after_wave", {}),
        "proposal_summaries": logistics_out.get("proposal_summaries", []),
        "skipped_locations": logistics_out.get("skipped_locations", []),
    }


def build_deterministic_fallback_briefing(
    sanitized: Dict[str, Any],
    reason: str = "GEMINI_API_KEY not configured",
) -> Dict[str, Any]:
    ranking: List[Dict[str, Any]] = sanitized.get("priority_ranking") or []
    top_zones = [
        f"{r.get('location_code')} ({r.get('severity_score')}/100, {r.get('severity_tier')})"
        for r in ranking[:3]
    ]
    blocked = sanitized.get("blocked_corridors") or []
    shortages = sanitized.get("remaining_shortages_after_wave") or {}
    shortage_alerts = [
        f"{k}: {v:,} units still unmet after initial dispatch wave"
        for k, v in shortages.items()
        if isinstance(v, (int, float)) and v > 0
    ]
    proposals = sanitized.get("proposal_summaries") or []
    priority_actions = [
        f"Review & approve dispatch from {p.get('depot')} to {p.get('location')} via {p.get('vehicle_type')} ({p.get('distance_km')} km, Safety: {p.get('safety_status')})."
        for p in proposals[:4]
    ]
    cited = [r.get("location_code") for r in ranking if r.get("location_code")] + list(blocked)

    return {
        "source": "deterministic_fallback",
        "model": "local-rule-summary",
        "fallback_reason": reason,
        "grounded_on_simulated_data": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "executive_summary": (
            f"Simulated scenario '{sanitized.get('scenario_name')}': "
            f"Top priority zones are {', '.join(top_zones) if top_zones else 'none'}. "
            f"{len(proposals)} dispatch proposal(s) await Commander authorization."
        ),
        "priority_actions": priority_actions or ["No active dispatch proposals pending review."],
        "supply_shortage_alerts": shortage_alerts or ["All immediate zone supply demands covered by wave proposals."],
        "corridor_risks": (
            [f"Blocked corridors avoided by deterministic routing: {', '.join(blocked)}"]
            if blocked
            else ["No completely blocked corridors detected."]
        ),
        "cited_codes": cited,
    }


class GeminiBriefingService:
    """Generates evidence-grounded briefings from sanitized agent outputs using Google Gemini API."""

    def generate(
        self,
        *,
        trace: Dict[str, Any],
        scenario_name: str,
        summary: str,
    ) -> Dict[str, Any]:
        sanitized = _sanitize_run_payload(trace, scenario_name, summary)
        settings = get_settings()
        api_key = (settings.resq_gemini_api_key or os.getenv("GEMINI_API_KEY", "")).strip()

        if not api_key:
            return build_deterministic_fallback_briefing(
                sanitized,
                reason="RESQ_GEMINI_API_KEY not configured; using deterministic local briefing.",
            )

        model = (settings.resq_gemini_model or "gemini-2.5-flash").strip()
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

        system_prompt = (
            "You are an emergency operations briefing assistant for RESQ AI. "
            "You MUST ONLY state facts, zone codes, corridor codes, numbers, and dispatch proposals "
            "present in the provided JSON. Do NOT invent coordinates, casualties, routes, or metrics. "
            "Clearly treat all data as SIMULATED. Return valid JSON with keys: "
            "executive_summary (string), priority_actions (array of strings), "
            "supply_shortage_alerts (array of strings), corridor_risks (array of strings), "
            "cited_codes (array of strings)."
        )

        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                "Generate an evidence-grounded Commander briefing from this sanitized "
                                "multi-agent simulation output:\n"
                                + json.dumps(sanitized, separators=(",", ":"))
                            )
                        }
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 700,
                "responseMimeType": "application/json",
            },
        }

        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.post(
                    endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": api_key,
                    },
                    json=body,
                )
            if resp.status_code != 200:
                return build_deterministic_fallback_briefing(
                    sanitized,
                    reason=f"Gemini API returned HTTP {resp.status_code}; fell back to deterministic briefing.",
                )

            payload = resp.json()
            text = (
                payload.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            parsed = json.loads(text)
            if not isinstance(parsed, dict) or not isinstance(parsed.get("executive_summary"), str):
                raise ValueError("Unexpected Gemini JSON schema")

            return {
                "source": "gemini",
                "model": model,
                "fallback_reason": None,
                "grounded_on_simulated_data": True,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "executive_summary": parsed.get("executive_summary", ""),
                "priority_actions": [str(x) for x in (parsed.get("priority_actions") or [])][:6],
                "supply_shortage_alerts": [str(x) for x in (parsed.get("supply_shortage_alerts") or [])][:6],
                "corridor_risks": [str(x) for x in (parsed.get("corridor_risks") or [])][:6],
                "cited_codes": [str(x) for x in (parsed.get("cited_codes") or [])][:15],
            }
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return build_deterministic_fallback_briefing(
                sanitized,
                reason="Gemini API unavailable or returned invalid JSON; fell back to deterministic briefing.",
            )
