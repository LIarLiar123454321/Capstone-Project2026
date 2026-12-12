"""Adapters for the checked-in CWA, Google Routes, TDX and OSM modules.

Only known fields are exposed. No raw responses, credentials, URLs from errors,
or guessed source timestamps are included in the shared envelope.
"""
from __future__ import annotations

import math
import re
from datetime import datetime
from typing import Any

from api.services.response_schema import TAIWAN_TZ


class NormalizationError(ValueError):
    """Upstream shape/value cannot be represented safely."""


def object_value(value: Any) -> dict:
    if not isinstance(value, dict):
        raise NormalizationError("Expected an object")
    if value.get("error") or value.get("success") is False:
        raise NormalizationError("Upstream failure")
    return value


def array_value(value: Any) -> list:
    if not isinstance(value, list):
        raise NormalizationError("Expected an array")
    return value


def text(value: Any) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise NormalizationError("Expected text")
    return value.strip() or None


def number(value: Any, *, minimum: float = 0, maximum: float | None = None,
           integer: bool = False) -> float | int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise NormalizationError("Expected a number")
    try:
        result = float(value)
    except (ValueError, OverflowError):
        raise NormalizationError("Invalid number") from None
    if (not math.isfinite(result) or result < minimum
            or (maximum is not None and result > maximum)
            or (integer and not result.is_integer())):
        raise NormalizationError("Number outside domain")
    return int(result) if integer else result


def timestamp(value: Any, *, assume_taiwan: bool = False) -> str | None:
    if value is None or value == "":
        return None
    try:
        # Dates alone are not instants.
        if isinstance(value, str) and not re.match(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}", value):
            raise ValueError
        dt = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None or dt.utcoffset() is None:
            if not assume_taiwan:
                raise ValueError
            dt = dt.replace(tzinfo=TAIWAN_TZ)
        return dt.astimezone(TAIWAN_TZ).isoformat()
    except (ValueError, TypeError, AttributeError):
        raise NormalizationError("Invalid or timezone-free timestamp") from None


def _source_time(item: dict) -> str | None:
    for key in ("source_updated_at", "SrcUpdateTime", "UpdateTime", "update_time"):
        if item.get(key) not in (None, ""):
            return timestamp(item[key])
    return None


def normalize_weather(raw: dict, county: str, district: str,
                      target_time: str | None = None) -> dict:
    """Read fetch_weather() raw CWA records without losing empty forecast values."""
    raw = object_value(raw)
    if str(raw.get("success")).lower() != "true":
        raise NormalizationError("CWA failure")
    records = object_value(raw.get("records"))
    county = county.strip().replace("台", "臺")
    district = district.strip().replace("台", "臺")
    target = timestamp(target_time) if target_time is not None else None
    forecasts = []
    for area in array_value(records.get("Locations")):
        area = object_value(area)
        if area.get("LocationsName", "").replace("台", "臺") != county:
            continue
        for location in array_value(area.get("Location")):
            location = object_value(location)
            if location.get("LocationName", "").replace("台", "臺") != district:
                continue
            for element in array_value(location.get("WeatherElement")):
                element = object_value(element)
                if element.get("ElementName") != "天氣預報綜合描述":
                    continue
                for slot in array_value(element.get("Time")):
                    slot = object_value(slot)
                    start = timestamp(slot.get("StartTime"), assume_taiwan=True)
                    end = timestamp(slot.get("EndTime"), assume_taiwan=True)
                    if start and end and end <= start:
                        raise NormalizationError("Invalid forecast interval")
                    if target is not None and not (start and end and start <= target < end):
                        continue
                    values = array_value(slot["ElementValue"] if slot.get("ElementValue") is not None else [])
                    description = text(object_value(values[0]).get("WeatherDescription")) if values else None
                    risk = "UNKNOWN"
                    if description:
                        if any(w in description for w in ("豪雨", "大雨", "雷雨", "雷陣雨")):
                            risk = "HIGH"
                        # "降雨機率" appears even in sunny forecasts; it is not
                        # evidence of a rain phenomenon or an official risk tier.
                        elif any(w in description for w in ("陣雨", "短暫雨", "小雨", "有雨")):
                            risk = "MEDIUM"
                    forecasts.append({"start_time": start, "end_time": end,
                                      "description": description, "rain_risk": risk,
                                      "rain_risk_basis": "description_rule" if description else None,
                                      "source_updated_at": (_source_time(slot) or _source_time(element)
                                                            or _source_time(location) or _source_time(area))})
    if not forecasts:
        raise LookupError("No matching forecasts")
    return {"county": county, "district": district, "target_time": target,
            "source_updated_at": _source_time(raw) or _source_time(records),
            "forecast_count": len(forecasts), "forecasts": forecasts}


def normalize_youbike(stations: list, availability: list, keyword: str | None = None) -> list:
    live_map = {}
    for item in array_value(availability):
        item = object_value(item)
        uid = text(item.get("StationUID"))
        if uid is not None:
            live_map[uid] = item
    result = []
    for station in array_value(stations):
        station = object_value(station)
        uid = text(station.get("StationUID"))
        name = text(object_value(station.get("StationName") or {}).get("Zh_tw"))
        address = text(object_value(station.get("StationAddress") or {}).get("Zh_tw"))
        if keyword and keyword not in (name or "") and keyword not in (address or ""):
            continue
        live = live_map.get(uid, {})
        position = object_value(station.get("StationPosition") or {})
        status = number(live.get("ServiceStatus"), minimum=-math.inf, integer=True)
        operating = {0: False, 1: True, 2: False}.get(status)
        rent = number(live.get("AvailableRentBikes"), integer=True)
        slots = number(live.get("AvailableReturnBikes"), integer=True)
        result.append({
            "station_uid": uid, "station_name": name, "address": address,
            "latitude": number(position.get("PositionLat"), minimum=-90, maximum=90),
            "longitude": number(position.get("PositionLon"), minimum=-180, maximum=180),
            "total_spaces": number(station.get("BikesCapacity"), integer=True),
            "available_rent_bikes": rent, "available_return_bikes": slots,
            "service_status_code": status,
            "service_status": {0: "stopped", 1: "operating", 2: "suspended"}.get(status, "unknown"),
            "is_operating": operating,
            "can_rent": operating and rent > 0 if operating is not None and rent is not None else None,
            "can_return": operating and slots > 0 if operating is not None and slots is not None else None,
            "source_updated_at": _source_time(live),
            "src_update_time": timestamp(live.get("SrcUpdateTime")),
            "update_time": timestamp(live.get("UpdateTime")),
            "station_updated_at": _source_time(station),
        })
    return result


def normalize_routes(routes: list) -> list:
    """get_routes() already parses Google durations; preserve exact distance_m."""
    result = []
    for raw in array_value(routes):
        raw = object_value(raw)
        item = {k: text(raw.get(k)) for k in (
            "origin", "destination", "travel_mode", "time_basis", "buffer_policy", "timezone")}
        for key in ("duration_seconds", "distance_m", "walking_distance_m", "walking_seconds",
                    "transfer_count", "transit_segment_count"):
            item[key] = number(raw.get(key), integer=key.endswith("count"))
        # Minute/km aliases remain in the legacy module, not the canonical data.
        item["buffer_seconds"] = (number(raw["buffer_minutes"]) * 60
                                  if raw.get("buffer_minutes") is not None else None)
        for key in ("requested_departure_time", "requested_arrival_time", "effective_arrival_time",
                    "estimated_departure_time", "estimated_arrival_time", "recommended_departure_time"):
            item[key] = timestamp(raw.get(key))
        item["source_updated_at"] = _source_time(raw)
        item["warnings"] = [text(x) for x in array_value(raw.get("warnings", []))]
        item["actual_modes"] = [text(x) for x in array_value(raw.get("actual_modes", []))]
        if raw.get("uses_transit") is not None and not isinstance(raw["uses_transit"], bool):
            raise NormalizationError("Invalid uses_transit")
        item["uses_transit"] = raw.get("uses_transit")
        item["steps"] = []
        for step in array_value(raw.get("steps", [])):
            step = object_value(step)
            normalized = {k: text(step.get(k)) for k in (
                "mode", "instructions", "line_name", "vehicle", "departure_stop", "arrival_stop", "headsign")}
            normalized.update({k: number(step.get(k), integer=k == "stop_count")
                               for k in ("duration_seconds", "distance_m", "stop_count")})
            normalized.update({k: timestamp(step.get(k)) for k in ("departure_time", "arrival_time")})
            item["steps"].append(normalized)
        result.append(item)
    return result


def _place(raw: dict) -> dict:
    raw = object_value(raw)
    result = {k: text(raw.get(k)) for k in (
        "osm_type", "name", "display_name", "category", "brand", "opening_hours", "phone", "website", "wheelchair")}
    result["osm_id"] = number(raw.get("osm_id"), integer=True)
    result["latitude"] = number(raw.get("latitude"), minimum=-90, maximum=90)
    result["longitude"] = number(raw.get("longitude"), minimum=-180, maximum=180)
    result["distance_m"] = number(raw.get("distance_m"))
    address = raw.get("address")
    # Nominatim address keys are already snake_case; reject unexpected shapes.
    if isinstance(address, dict):
        if any(not re.fullmatch(r"[a-z][a-z0-9_]*", k) for k in address):
            raise NormalizationError("Unexpected address keys")
        result["address"] = {k: text(v) for k, v in address.items()}
    else:
        result["address"] = text(address)
    result["source_updated_at"] = _source_time(raw)
    result["osm_data_timestamp"] = timestamp(raw.get("osm_data_timestamp"))
    result["is_open"] = None  # opening_hours is text, not a live opening status.
    return result


def normalize_places(raw: dict) -> dict:
    raw = object_value(raw)
    places = [_place(p) for p in array_value(raw.get("places"))]
    return {"attribution": "© OpenStreetMap contributors",
            "search_location": _place(raw["search_location"]) if raw.get("search_location") else None,
            "place_type": text(raw.get("place_type")), "radius_m": number(raw.get("radius_m")),
            "keyword": text(raw.get("keyword")), "result_count": len(places),
            "source_updated_at": _source_time(raw), "places": places}
