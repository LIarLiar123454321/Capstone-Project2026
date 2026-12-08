from copy import deepcopy
from datetime import datetime
import json
import re

import pytest

from api.services import normalizer as n
from api.services import tools
from api.services.response_schema import APIResponse, error_response


def weather_raw():
    return {"success": "true", "records": {"Locations": [{
        "LocationsName": "新北市", "Location": [{"LocationName": "淡水區",
        "WeatherElement": [{"ElementName": "天氣預報綜合描述", "Time": [
            {"StartTime": "2026-12-08 12:00:00", "EndTime": "2026-12-08 15:00:00",
             "ElementValue": [{"WeatherDescription": "陰短暫雨"}]},
            {"StartTime": "2026-12-08T15:00:00+08:00", "EndTime": "2026-12-08T18:00:00+08:00",
             "ElementValue": []}]}]}]}]}}


@pytest.mark.parametrize("description,expected", [
    ("晴。降雨機率20%。溫度攝氏24至27度。", "UNKNOWN"),
    ("陰。降雨機率90%。", "UNKNOWN"),
    ("短暫雨。降雨機率30%。", "MEDIUM"),
    ("雷陣雨。降雨機率80%。", "HIGH"),
])
def test_cwa_rain_probability_text_is_not_a_rain_phenomenon(description, expected):
    raw = weather_raw()
    slot = raw["records"]["Locations"][0]["Location"][0]["WeatherElement"][0]["Time"][0]
    slot["ElementValue"] = [{"WeatherDescription": description}]
    result = n.normalize_weather(raw, "新北市", "淡水區")
    assert result["forecasts"][0]["rain_risk"] == expected


def test_cwa_intervals_and_unknown():
    raw = weather_raw()
    original = deepcopy(raw)
    result = n.normalize_weather(raw, "新北市", "淡水區")
    assert result["forecasts"][0]["start_time"] == "2026-12-08T12:00:00+08:00"
    assert result["forecasts"][0]["rain_risk"] == "MEDIUM"
    assert result["forecasts"][1]["description"] is None
    assert result["forecasts"][1]["rain_risk"] == "UNKNOWN"
    assert result["source_updated_at"] is None
    assert raw == original
    boundary = n.normalize_weather(raw, "新北市", "淡水區", "2026-12-08T07:00:00Z")
    assert len(boundary["forecasts"]) == 1
    assert boundary["forecasts"][0]["description"] is None
    with pytest.raises(LookupError):
        n.normalize_weather(raw, "新北市", "淡水區", "2026-12-08T18:00:00+08:00")


@pytest.mark.parametrize("value", ["2026-12-08", "2026-12-08T13:00:00", "bad", 123])
def test_timezone_required(value):
    with pytest.raises(n.NormalizationError):
        n.timestamp(value)


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), -1, "invalid", []])
def test_invalid_numeric_values(value):
    with pytest.raises(n.NormalizationError):
        n.number(value)


@pytest.mark.parametrize("status,operating", [(None, None), (-1, None), (99, None), (0, False), (1, True), (2, False)])
def test_tdx_unknown_zero_missing_and_two_times(status, operating):
    stations = [{"StationUID": "A", "StationName": {"Zh_tw": "淡江"}}]
    live = [{"StationUID": "A", "ServiceStatus": status, "AvailableRentBikes": 0,
             "SrcUpdateTime": "2026-12-08T12:00:00+08:00", "UpdateTime": "2026-12-08T04:01:00Z"}]
    row = n.normalize_youbike(stations, live)[0]
    assert row["service_status_code"] == status
    assert row["is_operating"] is operating
    assert row["available_rent_bikes"] == 0
    assert row["available_return_bikes"] is None
    assert row["can_rent"] is (False if operating is not None else None)
    assert row["can_return"] is None
    assert row["src_update_time"] != row["update_time"]
    missing = n.normalize_youbike(stations, [])[0]
    assert missing["can_rent"] is None
    assert missing["service_status"] == "unknown"


def test_tdx_operating_positive_and_missing():
    rows = n.normalize_youbike([{"StationUID": "A"}], [
        {"StationUID": "A", "ServiceStatus": 1, "AvailableRentBikes": "3", "AvailableReturnBikes": "0"}])
    assert rows[0]["can_rent"] is True
    assert rows[0]["can_return"] is False


def test_routes_real_parser_precision_and_missing():
    from api.services.google_routes import parse_route
    now = datetime.fromisoformat("2026-12-08T12:00:00+08:00")
    raw = {"duration": "123.456s", "distanceMeters": 1234,
           "legs": [{"steps": [{"travelMode": "WALK", "staticDuration": "123.456s"}]}]}
    parsed = parse_route(raw, "A", "B", "WALK", now=now)
    result = n.normalize_routes([parsed])[0]
    assert result["duration_seconds"] == 123.456
    assert result["distance_m"] == 1234
    assert result["steps"][0]["distance_m"] is None
    assert result["walking_distance_m"] is None
    assert "distance_km" not in result and "duration_minutes" not in result
    empty = n.normalize_routes([parse_route({}, "A", "B", "TRANSIT", now=now)])[0]
    for key in ("distance_m", "duration_seconds", "walking_seconds", "walking_distance_m",
                "transfer_count", "transit_segment_count", "uses_transit"):
        assert empty[key] is None


def test_routes_unknown_mode_and_transit_missing_stop_count():
    from api.services.google_routes import parse_route
    route = {"legs": [{"steps": [{"travelMode": "TRANSIT", "transitDetails": {}}]}]}
    parsed = parse_route(route, "A", "B", "TRANSIT")
    assert parsed["steps"][0]["stop_count"] is None
    unknown = parse_route({"legs": [{"steps": [{}]}]}, "A", "B", "TRANSIT")
    assert unknown["uses_transit"] is None
    assert unknown["walking_seconds"] is None
    future = parse_route({"legs": [{"steps": [{"travelMode": "FUTURE_MODE"}]}]}, "A", "B", "TRANSIT")
    assert future["uses_transit"] is None
    assert future["walking_seconds"] is None


def test_osm_hours_attribution_and_null():
    result = n.normalize_places({"places": [{"name": "店", "opening_hours": "24/7",
                                "osm_data_timestamp": "2026-12-08T04:00:00Z"}]})
    place = result["places"][0]
    assert place["is_open"] is None
    assert place["distance_m"] is None
    assert place["opening_hours"] == "24/7"
    assert place["osm_data_timestamp"] == "2026-12-08T12:00:00+08:00"
    assert "OpenStreetMap" in result["attribution"]


def test_osm_existing_parser_preserves_snapshot_time(monkeypatch):
    from api.services import osm_places
    monkeypatch.setattr(osm_places, "request_json", lambda *args, **kwargs: {
        "osm3s": {"timestamp_osm_base": "2026-12-08T04:00:00Z"},
        "elements": [{"type": "node", "id": 123, "lat": 25, "lon": 121,
                      "tags": {"name": "銀行", "opening_hours": "24/7"}}],
    })
    places = osm_places.search_nearby(25, 121, "銀行")
    result = n.normalize_places({"places": places})
    assert result["places"][0]["osm_data_timestamp"] == "2026-12-08T12:00:00+08:00"
    assert result["places"][0]["source_updated_at"] is None


def test_explicit_null_cwa_description_and_routes():
    raw = weather_raw()
    raw["records"]["Locations"][0]["Location"][0]["WeatherElement"][0]["Time"][0]["ElementValue"] = None
    assert n.normalize_weather(raw, "新北市", "淡水區")["forecasts"][0]["description"] is None
    from api.services.google_routes import parse_route
    parsed = parse_route({"duration": None, "distanceMeters": None}, "A", "B", "TRANSIT")
    assert parsed["duration_seconds"] is None and parsed["distance_m"] is None


def test_four_tools_call_existing_modules(monkeypatch):
    from api.services import cwa_weather, google_routes, tdx_youbike, osm_places
    monkeypatch.setattr(cwa_weather, "fetch_weather", lambda county, district: weather_raw())
    monkeypatch.setattr(google_routes, "get_routes", lambda *args, **kwargs: [])
    monkeypatch.setattr(tdx_youbike, "get_bike_stations", lambda city: [{"StationUID": "A"}])
    monkeypatch.setattr(tdx_youbike, "get_bike_availability", lambda city: [])
    monkeypatch.setattr(osm_places, "search_nearby_by_address", lambda **kwargs: {"places": []})
    results = [tools.query_weather("新北市", "淡水區"), tools.query_routes("A", "B"),
               tools.query_youbike("新北市"), tools.query_places("淡江", "超商")]
    for result in results:
        APIResponse.model_validate(result)
        assert result["success"]
        json.dumps(result, allow_nan=False)
        def keys(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    assert re.fullmatch(r"[a-z][a-z0-9_]*", key)
                    keys(child)
            elif isinstance(value, list):
                for child in value:
                    keys(child)
        keys(result)


@pytest.mark.parametrize("call", [
    lambda: tools.query_weather("", "淡水區"),
    lambda: tools.query_weather("新北市", "淡水區", "2026-12-08 13:00:00"),
    lambda: tools.query_routes("A", "B", buffer_seconds=-1),
    lambda: tools.query_places("A", "銀行", radius_m=True),
    lambda: tools.query_youbike("臺北市", keyword=42),
])
def test_invalid_inputs_do_not_import_or_request(monkeypatch, call):
    monkeypatch.setattr(tools, "import_module", lambda name: pytest.fail("No import expected"))
    response = call()
    assert response["error"]["code"] == "INVALID_ARGUMENT"
    assert response["data"] is None
    assert datetime.fromisoformat(response["fetched_at"]).tzinfo is not None


def test_sensitive_exceptions_are_not_exposed(monkeypatch):
    def fail(*args):
        raise RuntimeError("Authorization Bearer SECRET_TEST_VALUE ?key=PRIVATE_TEST")
    monkeypatch.setattr(tools, "import_module", fail)
    response = tools.query_youbike("新北市")
    serialized = json.dumps(response)
    assert "SECRET_TEST_VALUE" not in serialized
    assert "PRIVATE_TEST" not in serialized
    assert response["error"]["code"] == "UPSTREAM_ERROR"


def test_invalid_upstream_and_empty_results():
    response = tools._query("TDX", "youbike", lambda: n.normalize_youbike({}, []))
    assert response["error"]["code"] == "INVALID_UPSTREAM_DATA"
    assert tools._query("TDX", "youbike", lambda: [])["data"] == []
    with pytest.raises(ValueError):
        APIResponse.model_validate({**error_response("CWA", "weather", "X", "error"), "success": True})
