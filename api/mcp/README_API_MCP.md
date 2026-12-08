# 生活秘書：API 標準化與 MCP Server

本次依 `C:\Users\gannn\-code-` 的五個實際模組整合，不使用先前對話中的假設函式。原始金鑰仍由專案 `.env` 或環境變數提供；沒有複製、輸出或提交金鑰。

## 資料夾配置

```text
api/
├── services/   API 查詢、資料標準化與共用回應
├── mcp/        MCP Server 與整合說明
├── tests/      自動測試
└── README/     各來源 API 使用說明
```

原本 `api` 第一層的 8 個 Python 檔案已集中到 `api/services`。函式名稱與參數保留，匯入路徑改為 `api.services`，例如 `from api.services.tools import query_weather`；外部程式如仍使用 `api.tools` 或 `api.cwa_weather`，也須改成新的路徑。`.env` 和 `data/weather` 仍位於專案根目錄之下。

## 檔案與原有介面

| 檔案 | 用途 |
|---|---|
| `api/services/response_schema.py` | Pydantic 共用 envelope、成功／失敗一致性驗證 |
| `api/services/normalizer.py` | 來源欄位、時間、數字與缺失值轉換 |
| `api/services/tools.py` | 四個可直接供 Python 呼叫的標準查詢函式 |
| `api/mcp/mcp_server.py` | 官方 MCP SDK 1.x FastMCP，註冊四個工具與輸出 schema |
| `api/tests/test_api_normalization.py` | 來源解析、標準化、錯誤與缺失值測試 |
| `api/tests/test_mcp_protocol.py` | 真正 subprocess/stdio 的握手、列出工具、工具呼叫 |
| `api/tests/mcp_fixture_server.py` | 僅供離線測試的資料替身，不用於正式服務 |

舊模組的函式名稱、參數與既有回傳欄位保留，其他組員可繼續呼叫。兩處必要的既有解析器調整：

- `google_routes.py` 新增精確 `distance_m`；既有 `distance_km`、`duration_minutes` 保留。原先把缺少距離、站數或未提供步驟推定為零的行為，改為 `None`，並增加缺失警示。呼叫端若對可能缺失值做算術，應先檢查 `is not None`。完整、已知的步驟若確實沒有步行或轉乘，仍可回傳真正的零。
- `osm_places.py` 附近地點新增 `source_updated_at` 與 `osm_data_timestamp`，保留來源有提供的時間；其他介面保留。

實際整合路徑：

| 新工具 | 使用的既有函式 | 原因 |
|---|---|---|
| `query_weather` | `cwa_weather.fetch_weather(county_name, district_name)` | 直接標準化原始預報，避免舊 parser 捨棄缺少描述的時段 |
| `query_routes` | `google_routes.get_routes(...)` | 沿用驗證、HTTP 查詢、班次及出門時間計算；秒數緩衝轉回舊介面的分鐘 |
| `query_youbike` | `get_bike_stations(city)`、`get_bike_availability(city)` | 舊 `get_youbike` 已把未知原始狀態碼轉成文字，且只保留一個更新時間；新層在相同來源資料上合併，保留兩個時間與原碼 |
| `query_places` | `osm_places.search_nearby_by_address(...)` | 沿用地址轉座標、限速與附近搜尋 |

`tdx_client.py` 的驗證、token 快取與重試保留；新 YouBike 包裝用鎖保護經由這個包裝發出的 token 操作。直接呼叫舊 TDX 函式仍依原模組的執行行為。

## 共用 JSON 契約

```json
{
  "success": true,
  "source": "TDX",
  "data_type": "youbike",
  "fetched_at": "2026-12-08T13:00:00+08:00",
  "data": [
    {
      "station_uid": "EXAMPLE",
      "available_rent_bikes": null,
      "service_status_code": 99,
      "service_status": "unknown",
      "is_operating": null,
      "can_rent": null
    }
  ],
  "error": null
}
```

以上是節錄的示意資料，實際站點物件另有地址、座標、車位、更新時間等欄位。

- 欄位採 `snake_case`；日期時間輸出 ISO 8601 `+08:00`；時間長度為秒、距離為公尺。標準化路線不輸出分鐘／公里別名。
- `source` 固定為 `CWA`、`Google Routes`、`TDX`、`OSM`；`data_type` 為 `weather`、`route`、`youbike`、`place`。
- `fetched_at` 是本次查詢及轉換完成時間；失敗時代表嘗試完成時間，不代表來源更新時間。
- `data`：weather 是包含 `forecasts` 的物件；route 與 youbike 是清單；place 是包含 `search_location`、`places` 的物件。
- 成功時 `error=null`；失敗時 `data=null`、`error={"code": "...", "message": "..."}`。不回傳原始例外、HTTP 回應全文或認證資訊。
- 零值與缺失值不同：實際 `0` 保留為零，缺少欄位／空數字／`None` 保留為 `null`；NaN、無限值、負距離、不合法座標或格式錯誤回傳 `INVALID_UPSTREAM_DATA`。
- YouBike 狀態 0/1/2 分別為 `stopped`/`operating`/`suspended`。其他碼原樣保留在 `service_status_code`，狀態為 `unknown`，`is_operating`、可借還判斷為 `null`。缺車數即使狀態已知，可借還判斷仍為 `null`。
- CWA 保留每個 `start_time`／`end_time`；查詢區間採 `[start_time, end_time)`。缺少描述保留該時段並標記 `rain_risk="UNKNOWN"`。HIGH/MEDIUM 僅依既有文字規則推導，`rain_risk_basis="description_rule"`，不是官方風險或降雨機率；不推定 LOW。
- 所有外部傳入查詢時間須包含時區。只有 CWA 原始預報的無時區時間，依現有模組的台灣時間約定補 `+08:00`。其他來源時間無時區則拒絕，不猜測。
- TDX `src_update_time` 與 `update_time` 分別保留；`source_updated_at` 優先選前者；站點基本資料時間另存 `station_updated_at`。
- CWA 原始資料若有已知更新時間欄位（`source_updated_at`、`SrcUpdateTime`、`UpdateTime`、`update_time`）才保留；未提供時為 `null`。不把查詢時間當發布時間。
- OSM `osm_data_timestamp` 是 Overpass 資料快照時間；`source_updated_at` 是元素更新時間，有提供才填。現行 `out center` 通常不含元素編輯時間，因此後者常為 `null`。保留 OSM attribution。
- `opening_hours` 原樣保留，`is_open=null`；沒有解析節日、時區與營業規則，不宣稱即時營業。
- Google Routes 現有回應沒有來源更新時間，`source_updated_at=null`。未知移動模式原字串保留，不據此推定沒有轉乘或步行。
- 成功查詢但無路線、無符合站點或附近地點：成功且空清單。CWA 查無地區／目標時間：`NOT_FOUND`。來源服務失敗不能當成空清單。

錯誤碼：`INVALID_ARGUMENT`（新介面參數錯誤）、`QUERY_REJECTED`（舊來源模組拒絕參數或設定）、`NOT_FOUND`、`INVALID_UPSTREAM_DATA`、`INTEGRATION_ERROR`、`UPSTREAM_ERROR`。MCP 協定本身無法解析的參數型態可能由 SDK 直接回傳工具驗證錯誤；進入工具後的查詢結果才套用 envelope。

## Windows PowerShell 執行

建議使用獨立環境，避免影響既有後端環境：

```powershell
Set-Location 'C:\Users\gannn\-code-'
py -3.12 -m venv .venv-mcp
& '.\.venv-mcp\Scripts\python.exe' -m pip install -r requirements_api.txt
& '.\.venv-mcp\Scripts\python.exe' -m pytest api/tests/test_api_normalization.py api/tests/test_mcp_protocol.py -q
& '.\.venv-mcp\Scripts\python.exe' api/mcp/mcp_server.py
```

不必啟用環境，避免 PowerShell 執行原則問題。`api/mcp/mcp_server.py` 使用 stdio，啟動後等待 MCP client 訊息屬正常行為，不是網頁伺服器；Ctrl+C 可停止。

根目錄現有 `.env` 需要 `CWA_API_KEY`、`GOOGLE_MAPS_API_KEY`、`TDX_CLIENT_ID`、`TDX_CLIENT_SECRET`；請在本機編輯器設定，不將值貼到聊天或 Git。正式啟動會載入根目錄 `.env`，不覆蓋已設定的環境變數。OSM 不需金鑰。

若直接用 Python 呼叫新介面，請先明確載入 `.env`（尤其 Google Routes）：

```python
from dotenv import load_dotenv
from api.services.tools import query_weather, query_routes, query_youbike, query_places

load_dotenv(override=False)  # 在專案根目錄執行
weather = query_weather("新北市", "淡水區", "2026-12-08T15:00:00+08:00")
routes = query_routes("淡江大學", "臺北車站", buffer_seconds=600)
bikes = query_youbike("新北市", "淡江")
places = query_places("淡江大學", "銀行", radius_m=1000, limit=10)
```

天氣日期為格式示例，實際測試請換成目前預報範圍內時間。以上直接呼叫會存取真實服務；Google 查詢可能計費。

MCP client 設定示例（依使用中的 client 放入對應設定位置）：

```json
{
  "mcpServers": {
    "life-assistant": {
      "command": "C:\\Users\\gannn\\-code-\\.venv-mcp\\Scripts\\python.exe",
      "args": ["C:\\Users\\gannn\\-code-\\api\\mcp\\mcp_server.py"]
    }
  }
}
```

四個工具名稱：`query_weather`、`query_routes`、`query_youbike`、`query_places`。不在設定 JSON 中放金鑰。

## 依賴與驗證範圍

已在 `requirements_api.txt` 新增 `mcp[cli]>=1.26,<2`、`tzdata`，並將 Pydantic 明確為 `>=2.11,<3`。採用官方 SDK 1.x 的 `mcp.server.fastmcp.FastMCP`，不是獨立 `fastmcp` 套件；跨到 SDK 2.x 必須重新驗證介面。參考：[官方 Python SDK](https://github.com/modelcontextprotocol/python-sdk)。

測試不呼叫真實外部 API，不使用金鑰或付費查詢。涵蓋缺失與零、未知狀態、來源時間、預報邊界、距離精度、錯誤隱私，並以真實 MCP 子程序完成握手、工具發現、四個離線成功呼叫，以及正式入口的四個參數錯誤呼叫。這不等於已驗證目前金鑰權限、服務可用性、即時預報或帳單狀態。未執行無關的 backend 資料庫測試。

2026-12-08 驗證結果：Windows／Python 3.12.0、MCP 1.30.0、Pydantic 2.14.4，`37 passed`。另依真實查詢回傳補上回歸測試：不再將「降雨機率」中的「降雨」視為下雨現象；只有晴、陰或機率資訊時，文字風險為 `UNKNOWN`，短暫雨為 `MEDIUM`，雷陣雨為 `HIGH`。未將機率數字自行換算風險門檻。`git diff --check` 通過，`.env` 確認仍被 Git 忽略。測試環境建在本次 Codex 工作區，沒有修改原專案虛擬環境。

原有未追蹤的 `requirements_api-lock.txt` 保持原樣，尚未更新以包含新依賴。若團隊需要完整鎖版，可在上述乾淨環境安裝完成後另行產生並檢視，不直接套用舊鎖檔：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -m pip freeze | Set-Content -Encoding utf8 requirements_api-lock.txt
```

## Git 上傳指令（由你執行）

目前只修改工作目錄，未執行 add、commit 或 push。上傳前確認沒有其他人的變更混入，並確認 `.env` 仍被忽略：

```powershell
Set-Location 'C:\Users\gannn\-code-'
git status --short
git check-ignore .env
git diff --check
git switch -c feature/api-normalization-mcp
git add -- .gitignore requirements_api.txt api/mcp/README_API_MCP.md api/services/README_API呼叫.md api/services api/mcp/mcp_server.py api/tests/test_api_normalization.py api/tests/test_mcp_protocol.py api/tests/mcp_fixture_server.py api/cwa_weather.py api/google_routes.py api/tdx_client.py api/tdx_youbike.py api/osm_places.py
git diff --cached --stat
git diff --cached
git commit -m "Add standardized API responses and LifeAssistant MCP tools"
git push -u origin feature/api-normalization-mcp
```

只加入列出的檔案；不使用 `git add .`，也未將現有未追蹤鎖檔加入這次變更。最後一行會上傳遠端，請自行確認審閱內容與遠端後執行。
