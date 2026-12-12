"""Public standardized query interfaces; legacy API functions remain callable."""
from __future__ import annotations

from importlib import import_module
from threading import Lock
from typing import Callable

from api.services.normalizer import (
    NormalizationError, normalize_places, normalize_routes, normalize_weather,
    normalize_youbike, number, timestamp,
)
from api.services.response_schema import error_response, success_response

_tdx_lock = Lock()  # Legacy token cache is shared between calls.


class InvalidInput(ValueError):
    pass


def _required(*values: str) -> None:
    if any(not isinstance(v, str) or not v.strip() for v in values):
        raise InvalidInput


def _optional_text(value: str | None) -> None:
    if value is not None and not isinstance(value, str):
        raise InvalidInput


def _time(value: str | None) -> None:
    if value is not None:
        try:
            if timestamp(value) is None:
                raise InvalidInput
        except NormalizationError:
            raise InvalidInput from None


def _query(source: str, data_type: str, operation: Callable) -> dict:
    try:
        return success_response(source, data_type, operation())
    except InvalidInput:
        code, message = "INVALID_ARGUMENT", "請檢查查詢參數；時間須包含時區。"
    except NormalizationError:
        code, message = "INVALID_UPSTREAM_DATA", "來源資料格式或數值不符合標準。"
    except LookupError:
        code, message = "NOT_FOUND", "查無符合條件的資料。"
    except (ImportError, AttributeError):
        code, message = "INTEGRATION_ERROR", "來源模組或依賴未安裝，或介面不相容。"
    except ValueError:
        code, message = "QUERY_REJECTED", "來源模組拒絕查詢，請檢查參數及設定。"
    except Exception:
        # Never echo str(exc), response bodies, headers, key values or stack traces.
        code, message = "UPSTREAM_ERROR", "來源查詢失敗，請檢查服務、連線及金鑰設定。"
    return error_response(source, data_type, code, message)


def query_weather(county: str, district: str, target_time: str | None = None) -> dict:
    """查詢行政區預報；target_time 為含時區 ISO 8601，省略時回傳全部時段。"""
    def operation():
        _required(county, district)
        _time(target_time)
        module = import_module("api.services.cwa_weather")
        raw = module.fetch_weather(county, district)
        return normalize_weather(raw, county, district, target_time)
    return _query("CWA", "weather", operation)


def query_routes(origin: str, destination: str, travel_mode: str = "TRANSIT",
                 departure_time: str | None = None, arrival_time: str | None = None,
                 buffer_seconds: float = 600) -> dict:
    """查詢候選路線；距離公尺、時間秒，出發／抵達時間擇一並包含時區。"""
    def operation():
        _required(origin, destination, travel_mode)
        _time(departure_time)
        _time(arrival_time)
        try:
            buffer = number(buffer_seconds)
        except NormalizationError:
            raise InvalidInput from None
        if buffer is None or (departure_time is not None and arrival_time is not None):
            raise InvalidInput
        module = import_module("api.services.google_routes")
        if travel_mode.upper() not in module.MODES:
            raise InvalidInput
        return normalize_routes(module.get_routes(
            origin, destination, travel_mode, departure_time=departure_time,
            arrival_time=arrival_time, buffer_minutes=buffer / 60,
        ))
    return _query("Google Routes", "route", operation)


def query_youbike(city: str, keyword: str | None = None) -> dict:
    """查詢站點及即時車位；未知營運狀態與缺失車數不推定為正常或零。"""
    def operation():
        _required(city)
        _optional_text(keyword)
        module = import_module("api.services.tdx_youbike")
        # Use the existing lower-level calls to retain status code and BOTH times.
        with _tdx_lock:
            stations = module.get_bike_stations(city)
            availability = module.get_bike_availability(city)
        return normalize_youbike(stations, availability, keyword)
    return _query("TDX", "youbike", operation)


def query_places(address: str, place_type: str, radius_m: int = 1000,
                 limit: int = 10, keyword: str | None = None) -> dict:
    """依地址搜尋附近設施；opening_hours 不代表即時營業狀態。"""
    def operation():
        _required(address, place_type)
        _optional_text(keyword)
        if (type(radius_m) is not int or not 1 <= radius_m <= 5000
                or type(limit) is not int or not 1 <= limit <= 100):
            raise InvalidInput
        module = import_module("api.services.osm_places")
        if place_type not in module.PLACE_TYPES:
            raise InvalidInput
        return normalize_places(module.search_nearby_by_address(
            address=address, place_type=place_type, radius_m=radius_m,
            limit=limit, keyword=keyword,
        ))
    return _query("OSM", "place", operation)
