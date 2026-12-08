"""LifeAssistant MCP over stdio. Stdout is reserved for protocol messages."""
from pathlib import Path
import sys

# Run directly from this subfolder while keeping project imports and .env rooted.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from mcp.server.fastmcp import FastMCP

from api.services import tools
from api.services.response_schema import APIResponse

mcp = FastMCP("LifeAssistant")


@mcp.tool()
def query_weather(county: str, district: str, target_time: str | None = None) -> APIResponse:
    """查詢行政區天氣預報；時間須為含時區 ISO 8601；省略時間回傳全部時段。"""
    return APIResponse.model_validate(tools.query_weather(county, district, target_time))


@mcp.tool()
def query_routes(origin: str, destination: str, travel_mode: str = "TRANSIT",
                 departure_time: str | None = None, arrival_time: str | None = None,
                 buffer_seconds: float = 600) -> APIResponse:
    """查詢路線；出發／抵達時間擇一且含時區，距離公尺、時間秒。"""
    return APIResponse.model_validate(tools.query_routes(
        origin, destination, travel_mode, departure_time, arrival_time, buffer_seconds))


@mcp.tool()
def query_youbike(city: str, keyword: str | None = None) -> APIResponse:
    """查詢 YouBike；未知狀態與缺失車位保留，不推定可借或可還。"""
    return APIResponse.model_validate(tools.query_youbike(city, keyword))


@mcp.tool()
def query_places(address: str, place_type: str, radius_m: int = 1000,
                 limit: int = 10, keyword: str | None = None) -> APIResponse:
    """搜尋附近設施；半徑 1–5000 公尺，營業時間文字不代表即時開門。"""
    return APIResponse.model_validate(tools.query_places(address, place_type, radius_m, limit, keyword))


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=False)
    mcp.run(transport="stdio")
