from pathlib import Path
import json
import sys
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from api.services.tools import (
    query_weather,
    query_routes,
    query_youbike,
    query_places,
)

def show_result(label, query):
    print(f"\n========== {label} ==========" , flush=True)
    print("查詢中，請稍候……", flush=True)
    result = query()
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), flush=True)
    return result


def main():
    load_dotenv(PROJECT_ROOT / ".env", override=False)

    show_result("CWA 天氣", lambda: query_weather("新北市", "淡水區"))

    # Google Routes API 可能計費。
    show_result("Google Routes 路線", lambda: query_routes(
        "新北市淡江大學", "臺北車站", travel_mode="TRANSIT", buffer_seconds=600,
    ))

    show_result("TDX YouBike", lambda: query_youbike("新北市", keyword="淡江"))

    show_result("OSM 附近設施", lambda: query_places(
        "新北市淡江大學", "銀行", radius_m=1000, limit=10,
    ))

    print("\n四個 API 查詢流程已完成，請查看各筆 success 與 error。", flush=True)


if __name__ == "__main__":
    main()
