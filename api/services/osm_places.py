
import math
import time
import threading
import requests

from functools import lru_cache
from pprint import pprint


# ==========================================
# 1. API 基本設定
# ==========================================

NOMINATIM_URL = "https://nominatim.openstreetmap.org"

OVERPASS_URL = (
    "https://overpass-api.de/api/interpreter"
)

HEADERS = {
    "User-Agent": "TKU-Capstone-LifeAssistant/1.0",
    "Accept-Language": "zh-TW"
}

SOURCE = "© OpenStreetMap contributors"

_nominatim_lock = threading.Lock()
_last_request = 0


# ==========================================
# 2. 支援的地點類型
# ==========================================

PLACE_TYPES = {
    "超商": ("shop", "convenience"),
    "超市": ("shop", "supermarket"),
    "餐廳": ("amenity", "restaurant"),
    "速食店": ("amenity", "fast_food"),
    "咖啡廳": ("amenity", "cafe"),
    "銀行": ("amenity", "bank"),
    "ATM": ("amenity", "atm"),
    "藥局": ("amenity", "pharmacy"),
    "醫院": ("amenity", "hospital"),
    "診所": ("amenity", "clinic"),
    "郵局": ("amenity", "post_office"),
    "停車場": ("amenity", "parking"),
    "加油站": ("amenity", "fuel"),
    "公廁": ("amenity", "toilets"),
    "公園": ("leisure", "park"),
    "圖書館": ("amenity", "library"),
    "自行車租借": ("amenity", "bicycle_rental"),
    "麵包店": ("shop", "bakery"),
    "百貨公司": ("shop", "department_store")
}


# ==========================================
# 3. 共用 HTTP 請求
# ==========================================

def request_json(url, params=None, data=None):

    try:

        if data is not None:

            response = requests.post(
                url,
                data=data,
                headers=HEADERS,
                timeout=(10, 90)
            )

        else:

            response = requests.get(
                url,
                params=params,
                headers=HEADERS,
                timeout=(10, 30)
            )

        if response.status_code == 429:
            raise RuntimeError(
                "API 請求過於頻繁，請稍後再試"
            )

        if response.status_code in (502, 503, 504):
            raise RuntimeError(
                "OSM API 暫時無法提供服務"
            )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.Timeout:
        raise RuntimeError("OSM API 查詢逾時") from None

    except requests.exceptions.RequestException as error:
        raise RuntimeError(
            f"OSM API 請求失敗：{type(error).__name__}"
        ) from None

    except ValueError:
        raise RuntimeError("API 回傳非有效 JSON") from None


# ==========================================
# 4. Nominatim 請求頻率控制
# ==========================================

def nominatim_get(endpoint, params):

    global _last_request

    with _nominatim_lock:

        elapsed = time.monotonic() - _last_request

        if elapsed < 1.1:
            time.sleep(1.1 - elapsed)

        try:

            return request_json(
                f"{NOMINATIM_URL}/{endpoint}",
                params=params
            )

        finally:

            _last_request = time.monotonic()


# ==========================================
# 5. 地址轉經緯度
# ==========================================

@lru_cache(maxsize=256)
def _geocode(query, limit, country):

    params = {
        "q": query,
        "format": "jsonv2",
        "addressdetails": 1,
        "limit": limit
    }

    if country:
        params["countrycodes"] = country

    return nominatim_get("search", params)


def geocode(query, limit=5, country="tw"):

    query = query.strip()

    if not query:
        raise ValueError("查詢地點不可為空")

    if not 1 <= limit <= 10:
        raise ValueError("limit 必須介於 1 到 10")

    data = _geocode(query, limit, country)

    results = []

    for item in data:

        results.append({
            "source": SOURCE,
            "name": item.get("name"),
            "display_name": item.get("display_name"),
            "latitude": float(item["lat"]),
            "longitude": float(item["lon"]),
            "address": item.get("address", {}),
            "osm_type": item.get("osm_type"),
            "osm_id": item.get("osm_id")
        })

    return results


# ==========================================
# 6. 經緯度轉地址
# ==========================================

def validate_coordinates(latitude, longitude):

    if not -90 <= latitude <= 90:
        raise ValueError("緯度不正確")

    if not -180 <= longitude <= 180:
        raise ValueError("經度不正確")


@lru_cache(maxsize=256)
def _reverse_geocode(latitude, longitude):

    return nominatim_get(
        "reverse",
        {
            "lat": latitude,
            "lon": longitude,
            "format": "jsonv2",
            "addressdetails": 1
        }
    )


def reverse_geocode(latitude, longitude):

    validate_coordinates(latitude, longitude)

    data = _reverse_geocode(latitude, longitude)

    if "error" in data:
        raise LookupError("查無相關地址")

    return {
        "source": SOURCE,
        "latitude": latitude,
        "longitude": longitude,
        "display_name": data.get("display_name"),
        "address": dict(data.get("address", {}))
    }


# ==========================================
# 7. 計算直線距離
# ==========================================

def calculate_distance(lat1, lon1, lat2, lon2):

    earth_radius = 6371000

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(phi1)
        * math.cos(phi2)
        * math.sin(dlon / 2) ** 2
    )

    return earth_radius * 2 * math.asin(
        math.sqrt(min(1, max(0, a)))
    )


# ==========================================
# 8. 組合地址
# ==========================================

def parse_address(tags):

    if tags.get("addr:full"):
        return tags["addr:full"]

    address_keys = [
        "addr:city",
        "addr:district",
        "addr:suburb",
        "addr:street",
        "addr:housenumber"
    ]

    address = "".join(
        tags.get(key, "")
        for key in address_keys
    )

    return address or None


# ==========================================
# 9. 搜尋附近地點
# ==========================================

def search_nearby(
    latitude,
    longitude,
    place_type,
    radius_m=1000,
    limit=10,
    keyword=None
):

    validate_coordinates(latitude, longitude)

    if place_type not in PLACE_TYPES:
        raise ValueError(
            f"不支援的地點類型：{place_type}"
        )

    if not 1 <= radius_m <= 5000:
        raise ValueError("搜尋半徑必須介於 1 到 5000 公尺")

    if not 1 <= limit <= 100:
        raise ValueError("limit 必須介於 1 到 100")

    key, value = PLACE_TYPES[place_type]

    query = f"""
    [out:json][timeout:45];
    nwr["{key}"="{value}"]
        (around:{radius_m},{latitude},{longitude});
    out center;
    """

    data = request_json(
        OVERPASS_URL,
        data={"data": query}
    )

    if data.get("remark"):
        raise RuntimeError(
            "Overpass 查詢可能不完整，請稍後再試"
        )

    results = []

    for element in data.get("elements", []):

        tags = element.get("tags", {})

        name = (
            tags.get("name:zh-Hant")
            or tags.get("name:zh")
            or tags.get("name")
            or tags.get("brand")
            or place_type
        )

        address = parse_address(tags)

        if keyword:

            search_text = " ".join([
                name,
                tags.get("name", ""),
                tags.get("brand", ""),
                tags.get("operator", ""),
                address or ""
            ]).casefold()

            if keyword.casefold() not in search_text:
                continue

        # Node 為座標，Way、Relation 使用中心點
        if element.get("type") == "node":

            lat = element.get("lat")
            lon = element.get("lon")

        else:

            center = element.get("center", {})

            lat = center.get("lat")
            lon = center.get("lon")

        if lat is None or lon is None:
            continue

        distance = calculate_distance(
            latitude,
            longitude,
            lat,
            lon
        )

        if distance > radius_m:
            continue

        results.append({
            "source": SOURCE,
            "osm_type": element.get("type"),
            "osm_id": element.get("id"),
            "name": name,
            "category": place_type,
            "brand": tags.get("brand"),
            "address": address,
            "latitude": lat,
            "longitude": lon,
            "distance_m": round(distance, 1),
            "opening_hours": tags.get("opening_hours"),
            # Keep source metadata separate from local query time.
            "source_updated_at": element.get("timestamp"),
            "osm_data_timestamp": data.get("osm3s", {}).get("timestamp_osm_base"),
            "phone": (
                tags.get("contact:phone")
                or tags.get("phone")
            ),
            "website": (
                tags.get("contact:website")
                or tags.get("website")
            ),
            "wheelchair": tags.get("wheelchair")
        })

    results.sort(
        key=lambda item: item["distance_m"]
    )

    return results[:limit]


# ==========================================
# 10. 根據地名搜尋附近設施
# ==========================================

def search_nearby_by_address(
    address,
    place_type,
    radius_m=1000,
    limit=10,
    keyword=None
):

    locations = geocode(address, limit=1)

    if not locations:
        raise LookupError(f"找不到地點：{address}")

    location = locations[0]

    places = search_nearby(
        latitude=location["latitude"],
        longitude=location["longitude"],
        place_type=place_type,
        radius_m=radius_m,
        limit=limit,
        keyword=keyword
    )

    return {
        "source": SOURCE,
        "search_location": location,
        "place_type": place_type,
        "radius_m": radius_m,
        "keyword": keyword,
        "result_count": len(places),
        "places": places
    }


# ==========================================
# 11. 獨立執行測試
# ==========================================

if __name__ == "__main__":

    print("========== OSM 地點查詢系統 ==========")

    print("\n支援地點：")
    print("、".join(PLACE_TYPES.keys()))

    try:

        address = input("\n請輸入查詢地點：").strip()

        place_type = input("請輸入地點類型：").strip()

        radius = int(
            input("搜尋半徑（公尺）：")
        )

        keyword = input(
            "店家關鍵字（可留空）："
        ).strip()

        result = search_nearby_by_address(
            address=address,
            place_type=place_type,
            radius_m=radius,
            keyword=keyword or None
        )

        pprint(result, sort_dicts=False)

    except (ValueError, LookupError, RuntimeError) as error:

        print("查詢失敗：", error)
