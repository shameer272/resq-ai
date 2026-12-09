import json
from types import SimpleNamespace

from app.agents.risk import compute_location_severity
from app.agents.routing import RouteOption
from app.agents.safety import SafetyAgent
from app.agents.weather import LocationWeatherAssessment, WeatherAgent
from app.services.gemini_briefing import _sanitize_run_payload
from tests.conftest import login_as


def _make_loc(**overrides):
    defaults = dict(
        code="LOC-TEST",
        name="Test Ward",
        population_total=10000,
        population_affected=8000,
        vulnerable_count=2000,
        medical_urgency_index=0.8,
        infrastructure_damage_index=0.7,
        shelter_deficit_ratio=0.6,
        hours_since_resupply=24.0,
        wind_kph=50.0,
        rainfall_mm_hr=30.0,
        flood_depth_m=0.5,
        visibility_km=4.0,
        demand_water_liters=3000,
        demand_food_rations=1200,
        demand_medical_kits=75,
        demand_shelter_kits=100,
        demand_fuel_liters=400,
        access_mode="ROAD",
        status="ACTIVE_EMERGENCY",
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_weather_and_severity_unit_math():
    loc = _make_loc(wind_kph=110.0, visibility_km=0.6, flood_depth_m=1.2)
    w_res = WeatherAgent().evaluate([loc], [], multiplier=1.0)
    assessment = w_res["assessments"]["LOC-TEST"]
    assert assessment.air_restricted is True
    assert 0.0 < assessment.weather_hazard_index <= 1.0

    sev = compute_location_severity(loc, assessment.weather_hazard_index)
    assert 55.0 <= sev["score"] <= 100.0
    assert sev["tier"] in ("HIGH", "CRITICAL")
    assert set(sev["breakdown"]["contributions"].keys()) == set(sev["breakdown"]["weights"].keys())


def test_safety_agent_deterministic_rules():
    safety = SafetyAgent()
    feasible_route = RouteOption(
        depot_code="DEP-1",
        location_code="LOC-TEST",
        vehicle_type="TRUCK",
        feasible=True,
        route_summary="DEP-1 -> LOC-TEST",
        corridor_codes=["C1"],
        route_coords=[[11.5, 79.5], [11.6, 79.6]],
        distance_km=15.0,
        estimated_hours=0.8,
        route_risk_score=25.0,
    )
    calm_weather = LocationWeatherAssessment("LOC-TEST", 40, 10, 0.3, 5.0, 0.2, False, False, "ok")

    # 1. AIR_OR_BOAT blocks TRUCK
    air_loc = _make_loc(access_mode="AIR_OR_BOAT")
    assert safety.evaluate(air_loc, feasible_route, calm_weather, "TRUCK").status == "BLOCKED"
    assert safety.evaluate(air_loc, feasible_route, calm_weather, "HELICOPTER").status == "PASS"

    # 2. 4X4_ONLY blocks TRUCK, allows CONVOY_4X4
    four_loc = _make_loc(access_mode="4X4_ONLY")
    assert safety.evaluate(four_loc, feasible_route, calm_weather, "TRUCK").status == "BLOCKED"
    assert safety.evaluate(four_loc, feasible_route, calm_weather, "CONVOY_4X4").status == "PASS"

    # 3. Deep flood blocks TRUCK (>1.1m)
    deep_weather = LocationWeatherAssessment("LOC-TEST", 50, 30, 1.3, 3.0, 0.7, False, False, "flooded")
    road_loc = _make_loc(access_mode="ROAD")
    assert safety.evaluate(road_loc, feasible_route, deep_weather, "TRUCK").status == "BLOCKED"

    # 4. High wind blocks HELICOPTER
    gale_weather = LocationWeatherAssessment("LOC-TEST", 105, 30, 0.4, 0.5, 0.8, True, False, "gale")
    assert safety.evaluate(air_loc, feasible_route, gale_weather, "HELICOPTER").status == "BLOCKED"


def test_gemini_briefing_sanitization_and_fallback_endpoint(client, monkeypatch):
    # Ensure sanitizer strips/never includes PII fields
    sanitized = _sanitize_run_payload(
        trace={"agents": []},
        scenario_name="Cyclone Test",
        summary="Summary",
    )
    serialized = json.dumps(sanitized)
    assert "commander" not in serialized
    assert "Resq" not in serialized
    assert sanitized["is_simulated"] is True

    # Observer cannot generate briefings (403)
    obs_csrf = login_as(client, "observer", "ResqObserver!2026")
    runs = client.get("/api/simulation/runs").json()
    run_id = runs[0]["id"]
    obs_res = client.post(
        f"/api/simulation/runs/{run_id}/briefing",
        headers={"X-CSRF-Token": obs_csrf},
    )
    assert obs_res.status_code == 403

    # Without GEMINI_API_KEY, operator gets clean deterministic fallback persisted to DB
    from app import config

    monkeypatch.setenv("RESQ_GEMINI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    config.get_settings.cache_clear()

    cmd_csrf = login_as(client, "commander", "ResqCommander!2026")
    fb_res = client.post(
        f"/api/simulation/runs/{run_id}/briefing",
        headers={"X-CSRF-Token": cmd_csrf},
    )
    assert fb_res.status_code == 200
    fb_data = fb_res.json()["briefing"]
    assert fb_data["source"] == "deterministic_fallback"
    assert fb_data["grounded_on_simulated_data"] is True

    # With GEMINI_API_KEY configured & mocked Gemini HTTP 200, returns source="gemini"
    monkeypatch.setenv("RESQ_GEMINI_API_KEY", "test-fake-key-never-logged")
    config.get_settings.cache_clear()

    class MockResp:
        status_code = 200

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "executive_summary": "Simulated Cyclone Kaveri briefing grounded on LOC-DELTA.",
                                            "priority_actions": ["Approve helicopter lift to LOC-DELTA."],
                                            "supply_shortage_alerts": ["water_liters demand exceeds initial wave."],
                                            "corridor_risks": ["COR-BRIDGE-01 remains BLOCKED."],
                                            "cited_codes": ["LOC-DELTA", "COR-BRIDGE-01"],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }

    from app.services import gemini_briefing

    captured_headers = {}

    class MockClientCtx:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            captured_headers.update(headers or {})
            assert "key=" not in url
            return MockResp()

    monkeypatch.setattr(gemini_briefing.httpx, "Client", MockClientCtx)
    try:
        gem_res = client.post(
            f"/api/simulation/runs/{run_id}/briefing",
            headers={"X-CSRF-Token": cmd_csrf},
        )
        assert gem_res.status_code == 200
        gem_data = gem_res.json()["briefing"]
        assert gem_data["source"] == "gemini"
        assert "LOC-DELTA" in gem_data["cited_codes"]
        assert captured_headers.get("x-goog-api-key") == "test-fake-key-never-logged"

        # Simulate Gemini HTTP 500 failure -> deterministic fallback
        class ErrorResp:
            status_code = 500

        class ErrorClientCtx(MockClientCtx):
            def post(self, url, headers=None, json=None):
                return ErrorResp()

        monkeypatch.setattr(gemini_briefing.httpx, "Client", ErrorClientCtx)
        err_res = client.post(
            f"/api/simulation/runs/{run_id}/briefing",
            headers={"X-CSRF-Token": cmd_csrf},
        )
        assert err_res.status_code == 200
        assert err_res.json()["briefing"]["source"] == "deterministic_fallback"
        assert "500" in err_res.json()["briefing"]["fallback_reason"]

        # Simulate Gemini network timeout -> deterministic fallback
        import httpx

        class TimeoutClientCtx(MockClientCtx):
            def post(self, url, headers=None, json=None):
                raise httpx.TimeoutException("Timed out calling Gemini API")

        monkeypatch.setattr(gemini_briefing.httpx, "Client", TimeoutClientCtx)
        to_res = client.post(
            f"/api/simulation/runs/{run_id}/briefing",
            headers={"X-CSRF-Token": cmd_csrf},
        )
        assert to_res.status_code == 200
        assert to_res.json()["briefing"]["source"] == "deterministic_fallback"
        assert "unavailable" in to_res.json()["briefing"]["fallback_reason"].lower()
    finally:
        monkeypatch.delenv("RESQ_GEMINI_API_KEY", raising=False)
        config.get_settings.cache_clear()
