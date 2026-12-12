# 生活秘書 API 與 MCP 使用說明

這個模組提供天氣、交通路線、YouBike 和附近設施查詢。四個來源的資料會先整理成共用格式，供專案內的 Python 程式使用，也能透過 MCP 讓 AI Agent 呼叫。

## 目錄

```text
api/
├── services/            API 查詢與資料轉換
│   ├── cwa_weather.py
│   ├── google_routes.py
│   ├── tdx_client.py
│   ├── tdx_youbike.py
│   ├── osm_places.py
│   ├── response_schema.py
│   ├── normalizer.py
│   └── tools.py
├── mcp/                 MCP Server 與本說明
├── tests/               自動測試
├── README/              各來源 API 的說明
└── api_call_example.py  四個 API 的呼叫範例
```

平常整合功能時，從 `api.services.tools` 匯入查詢函式即可。`normalizer.py` 負責欄位與單位轉換，`response_schema.py` 負責檢查共用回傳格式。

## 安裝與設定

以下指令都在專案根目錄執行。請將路徑換成自己的專案位置。

```powershell
Set-Location 'C:\Users\gannn\-code-'
py -3.12 -m venv .venv-mcp
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -m pip install --upgrade pip
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -m pip install -r requirements_api.txt
```

已建立環境的話，不用重新建立。這裡直接指定虛擬環境內的 Python，所以不必先啟用環境。`-X utf8` 是為了避免 Windows 用 CP950 讀取中文檔案時出錯。

在專案根目錄的 `.env` 設定以下變數：

| 來源 | 需要的變數 |
|---|---|
| CWA | `CWA_API_KEY` |
| Google Routes | `GOOGLE_MAPS_API_KEY` |
| TDX | `TDX_CLIENT_ID`、`TDX_CLIENT_SECRET` |
| OSM | 不需要金鑰 |

`.env` 放在專案根目錄，不用搬進 `api`。請使用自己的金鑰，並確認 `.env` 沒有加入 Git。Google Routes 查詢可能產生費用。

目前使用官方 MCP SDK 1.x 的 `FastMCP`，依賴已列在 `requirements_api.txt`，不需要另外安裝獨立的 `fastmcp` 套件。

## 直接呼叫 API

組員的 Python 程式可以直接使用這四個函式：

| 函式 | 範例 | 結果位置 |
|---|---|---|
| `query_weather` | `query_weather("新北市", "淡水區")` | `data.forecasts` |
| `query_routes` | `query_routes("淡江大學", "臺北車站", buffer_seconds=600)` | `data` |
| `query_youbike` | `query_youbike("新北市", keyword="淡江")` | `data` |
| `query_places` | `query_places("淡江大學", "銀行", radius_m=1000, limit=10)` | `data.places` |

例如，在專案根目錄新增一支程式查詢天氣：

```python
from pathlib import Path
from dotenv import load_dotenv
from api.services.tools import query_weather

load_dotenv(Path(__file__).resolve().parent / ".env", override=False)
result = query_weather("新北市", "淡水區")

if result["success"]:
    for forecast in result["data"]["forecasts"]:
        print(forecast["start_time"], forecast["description"])
else:
    print(result["error"]["code"], result["error"]["message"])
```

若要一次查看四個 API 的實際回應，可以執行現有範例。程式會逐一顯示查詢進度與 JSON 結果，也會呼叫 Google Routes。

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 api/api_call_example.py
```

各 API 的呼叫指令與參數整理在 [API 呼叫說明](../services/README_API呼叫.md)。舊程式若仍使用 `from api.tools ...`，請改成 `from api.services.tools ...`；其他搬進 `services` 的模組也一樣。

## 透過 MCP 呼叫

MCP Server 提供同名的四個工具：`query_weather`、`query_routes`、`query_youbike`、`query_places`。

在支援這種設定格式的 MCP 用戶端加入以下內容，並將路徑換成自己的位置：

```json
{
  "mcpServers": {
    "life-assistant": {
      "command": "C:\\Users\\gannn\\-code-\\.venv-mcp\\Scripts\\python.exe",
      "args": ["-X", "utf8", "C:\\Users\\gannn\\-code-\\api\\mcp\\mcp_server.py"]
    }
  }
}
```

用戶端會啟動 Server，並傳送工具呼叫。Server 會自行載入專案根目錄的 `.env`，不覆蓋已設定的環境變數，設定檔不必放金鑰。

也可以在 PowerShell 手動啟動：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 api/mcp/mcp_server.py
```

目前使用 stdio 通訊，啟動後等待訊息是正常的，不會開啟網頁。不要在這個視窗輸入文字或按 Enter，否則空白行也會被當成 JSON 解析，出現 `Invalid JSON`。要停止請按 Ctrl+C；要驗證工具呼叫，請使用下面的測試指令。

## 回傳資料怎麼看

四個工具的外層格式相同。以下是 YouBike 查詢成功、但沒有符合站點的例子：

```json
{
  "success": true,
  "source": "TDX",
  "data_type": "youbike",
  "fetched_at": "2026-12-09T10:00:00+08:00",
  "data": [],
  "error": null
}
```

先檢查 `success`，再讀取 `data`。失敗時 `data` 為 `null`，原因放在 `error.code` 和 `error.message`。無路線、無站點或無附近設施時，對應清單可以是空的；來源服務失敗則會回傳錯誤。

欄位名稱統一用 `snake_case`，距離用公尺、時間長度用秒，日期時間包含時區。指定出發、抵達或預報時間時，也要帶時區，例如 `2026-12-09T15:00:00+08:00`。預報時間需在目前查得到的範圍內。

資料判讀時有幾點要留意：

- `null` 代表資料缺失或無法確定，不能當成零。例如 YouBike 車數為 `0` 才是真的沒車，`null` 是沒有取得車數。
- `fetched_at` 是這次查詢完成的時間，`source_updated_at` 才是來源資料的更新時間。來源沒提供就保留 `null`，不拿查詢時間補上。
- YouBike 狀態碼 0、1、2 分別是停止、正常及暫停營運。其他碼會保留原值，標成 `unknown`，可借還判斷為 `null`。`src_update_time`、`update_time` 和站點基本資料更新時間也會分開保留。
- CWA 保留每段預報的開始與結束時間，比對時包含開始、不包含結束。原始預報若沒有時區，依台灣時間處理；其他來源時間沒有時區則拒絕轉換。缺少天氣描述時仍保留時段。
- `rain_risk` 是依天氣文字判斷的結果，不是官方風險分級。短暫雨為 `MEDIUM`、雷陣雨等較強降雨描述為 `HIGH`；只有晴、陰或降雨機率資訊時保留 `UNKNOWN`，不自行換算成低風險。
- Google Routes 缺少距離、步驟或班次資訊時，相關數值可能是 `null`。原有解析函式仍保留分鐘、公里欄位；經過 `tools` 回傳的路線則統一使用秒與公尺。
- OSM 的 `opening_hours` 保留原始文字，`is_open` 為 `null`，不能據此確認現在有沒有營業。`osm_data_timestamp` 是資料快照時間，與個別地點的更新時間不同，回傳中也會保留 OpenStreetMap 來源標示。

## 測試

執行全部 API 與 MCP 測試：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -m pytest api/tests -v
```

目前共有 37 項測試，涵蓋資料轉換、缺失值、未知狀態、預報時段，以及 MCP 的啟動、工具列表和呼叫流程。測試使用離線資料，不會呼叫真實外部 API。金鑰與服務連線是否可用，要另外執行 API 查詢確認。

只檢查 MCP 通訊時，可以執行：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -m pytest api/tests/test_mcp_protocol.py -v
```

## 常見錯誤

| 錯誤 | 先檢查什麼 |
|---|---|
| `INVALID_ARGUMENT` | 參數是否空白、時間是否含時區、搜尋半徑與筆數是否超出範圍 |
| `QUERY_REJECTED` | 來源模組對參數或設定的限制 |
| `NOT_FOUND` | 地區、地址或指定時間是否查得到 |
| `INVALID_UPSTREAM_DATA` | 來源回傳的欄位、數字或時間是否符合預期 |
| `INTEGRATION_ERROR` | 套件是否安裝完成，匯入路徑是否正確 |
| `UPSTREAM_ERROR` | 網路、金鑰、服務權限或來源服務是否正常 |

MCP 用戶端傳入無法解析的參數型態時，也可能直接收到 SDK 的驗證錯誤。查詢錯誤不會附上原始例外或認證資訊；需要協助時，提供錯誤碼和訊息即可，不要貼出 `.env`。
