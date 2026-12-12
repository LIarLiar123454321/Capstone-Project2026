
import math
from pprint import pprint
from api.services.tdx_client import tdx_get


# ==========================================
# 1. 縣市名稱對照表
# ==========================================

CITY_CODES = {
    "臺北市": "Taipei",
    "新北市": "NewTaipei",
    "桃園市": "Taoyuan",
    "新竹市": "Hsinchu",
    "新竹縣": "HsinchuCounty",
    "苗栗縣": "MiaoliCounty",
    "臺中市": "Taichung",
    "彰化縣": "ChanghuaCounty",
    "南投縣": "NantouCounty",
    "雲林縣": "YunlinCounty",
    "嘉義市": "Chiayi",
    "嘉義縣": "ChiayiCounty",
    "臺南市": "Tainan",
    "高雄市": "Kaohsiung",
    "屏東縣": "PingtungCounty",
    "臺東縣": "TaitungCounty",
    "花蓮縣": "HualienCounty",
    "宜蘭縣": "YilanCounty",
    "基隆市": "Keelung",
    "澎湖縣": "PenghuCounty",
    "金門縣": "KinmenCounty",
    "連江縣": "LienchiangCounty"
}


def get_city_code(city):

    city = city.strip().replace("台", "臺")

    if city in CITY_CODES:
        return CITY_CODES[city]

    if city in CITY_CODES.values():
        return city

    raise ValueError(f"不支援的縣市：{city}")


# ==========================================
# 2. 取得站點基本資料
# ==========================================

def get_bike_stations(city):

    city_code = get_city_code(city)

    return tdx_get(
        f"v2/Bike/Station/City/{city_code}"
    )


# ==========================================
# 3. 取得即時車輛資訊
# ==========================================

def get_bike_availability(city):

    city_code = get_city_code(city)

    return tdx_get(
        f"v2/Bike/Availability/City/{city_code}"
    )


# ==========================================
# 4. 合併站點與即時資訊
# ==========================================

def get_youbike(city, keyword=None):

    stations = get_bike_stations(city)

    availability = get_bike_availability(city)

    availability_map = {
        item["StationUID"]: item
        for item in availability
        if "StationUID" in item
    }

    results = []

    for station in stations:

        uid = station.get("StationUID")

        name = station.get(
            "StationName", {}
        ).get("Zh_tw", "")

        address = station.get(
            "StationAddress", {}
        ).get("Zh_tw", "")

        if keyword:
            if keyword not in name and keyword not in address:
                continue

        position = station.get("StationPosition", {})

        live = availability_map.get(uid, {})

        status = live.get("ServiceStatus")

        rent_bikes = live.get("AvailableRentBikes")
        return_bikes = live.get("AvailableReturnBikes")

        results.append({
            "source": "TDX",
            "station_uid": uid,
            "station_name": name,
            "address": address,
            "latitude": position.get("PositionLat"),
            "longitude": position.get("PositionLon"),
            "total_spaces": station.get("BikesCapacity"),
            "available_rent_bikes": rent_bikes,
            "available_return_bikes": return_bikes,
            "service_status": {
                0: "停止營運",
                1: "正常營運",
                2: "暫停營運"
            }.get(status, "未知"),
            "can_rent": (
                status == 1 and rent_bikes > 0
                if rent_bikes is not None and status is not None
                else None
            ),
            "can_return": (
                status == 1 and return_bikes > 0
                if return_bikes is not None and status is not None
                else None
            ),
            "update_time": live.get(
                "SrcUpdateTime"
            ) or live.get("UpdateTime")
        })

    return results


# ==========================================
# 5. 計算兩點直線距離（公尺）
# ==========================================

def calculate_distance(lat1, lon1, lat2, lon2):

    radius = 6371000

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

    return radius * 2 * math.asin(
        math.sqrt(min(1, a))
    )


# ==========================================
# 6. 搜尋附近 YouBike 站點
# ==========================================

def get_nearby_youbike(
    city,
    latitude,
    longitude,
    radius_m=500,
    limit=10,
    purpose="all"
):

    if purpose not in ("all", "rent", "return"):
        raise ValueError("purpose 必須是 all、rent 或 return")

    if radius_m <= 0 or limit <= 0:
        raise ValueError("搜尋半徑及站點數量必須大於 0")

    stations = get_youbike(city)

    results = []

    for station in stations:

        lat = station["latitude"]
        lon = station["longitude"]

        if lat is None or lon is None:
            continue

        if purpose == "rent" and not station["can_rent"]:
            continue

        if purpose == "return" and not station["can_return"]:
            continue

        distance = calculate_distance(
            latitude, longitude, lat, lon
        )

        if distance <= radius_m:

            station["distance_m"] = round(distance, 1)

            results.append(station)

    results.sort(
        key=lambda item: item["distance_m"]
    )

    return results[:limit]


# ==========================================
# 7. 獨立執行測試
# ==========================================

if __name__ == "__main__":

    city = input("請輸入縣市：")
    keyword = input("請輸入站點關鍵字：")

    try:

        results = get_youbike(city, keyword)

        print(f"\n共找到 {len(results)} 個站點\n")

        for station in results:
            pprint(station, sort_dicts=False)
            print("-" * 40)

    except (ValueError, RuntimeError) as error:
        print("查詢失敗：", error)
