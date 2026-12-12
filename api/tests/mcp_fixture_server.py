"""Offline test server. Run by test_mcp_protocol.py, never used in production."""
from pathlib import Path
import sys
import runpy
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from api.services import tools
mcp = runpy.run_path(str(ROOT / "api" / "mcp" / "mcp_server.py"))["mcp"]
from test_api_normalization import weather_raw


modules = {
    "api.services.cwa_weather": SimpleNamespace(fetch_weather=lambda *args: weather_raw()),
    "api.services.google_routes": SimpleNamespace(MODES={"TRANSIT"}, get_routes=lambda *args, **kwargs: []),
    "api.services.tdx_youbike": SimpleNamespace(
        get_bike_stations=lambda city: [{"StationUID": "A"}],
        get_bike_availability=lambda city: []),
    "api.services.osm_places": SimpleNamespace(PLACE_TYPES={"銀行"},
        search_nearby_by_address=lambda **kwargs: {"places": [], "place_type": "銀行"}),
}
tools.import_module = modules.__getitem__

if __name__ == "__main__":
    mcp.run(transport="stdio")
