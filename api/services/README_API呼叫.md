# 生活秘書四個 API 呼叫指令說明

以下指令在 Windows PowerShell 執行，透過 `api.services.tools` 呼叫已標準化的天氣、路線、YouBike 與附近地點查詢。每次查詢先看 `success`，成功時讀取 `data`，失敗時查看 `error`。

## 執行前準備

切換到專案目錄：

```powershell
Set-Location 'C:\Users\gannn\-code-'
```

如果已完成套件安裝，可直接跳到各 API 指令。首次使用才需建立環境並安裝套件：

```powershell
py -3.12 -m venv .venv-mcp
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -m pip install --upgrade pip
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -m pip install -r requirements_api.txt
```

確認安裝成功再執行查詢。`-X utf8` 可避免 CP950 讀取中文套件清單失敗。指令已指定 `.venv-mcp` 的 Python，不需要切換目前啟用的虛擬環境。

專案根目錄 `.env` 需有以下變數；請在本機設定實際值，不要將金鑰貼到聊天或提交到 Git。

| API | 環境變數 |
|---|---|
| CWA | `CWA_API_KEY` |
| Google Routes | `GOOGLE_MAPS_API_KEY` |
| TDX YouBike | `TDX_CLIENT_ID`、`TDX_CLIENT_SECRET` |
| OSM | 不需要金鑰 |

## CWA 天氣預報

查詢新北市淡水區全部預報時段：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from dotenv import load_dotenv; load_dotenv(); from api.services.tools import query_weather; import json; result = query_weather('新北市', '淡水區'); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

查詢指定時間：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from dotenv import load_dotenv; load_dotenv(); from api.services.tools import query_weather; import json; result = query_weather('新北市', '淡水區', '2026-12-09T15:00:00+08:00'); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

指定時間為格式示例，請改成目前預報涵蓋的日期時間，並保留時區。比對區間包含開始時間、不包含結束時間。

| 參數 | 說明 |
|---|---|
| `county` | 縣市，例如新北市 |
| `district` | 行政區，例如淡水區 |
| `target_time` | 選填，含時區的 ISO 8601 日期時間；省略則取得全部時段 |

成功資料位於 `data.forecasts`，包含 `start_time`、`end_time`、`description`、`rain_risk` 等欄位。

`rain_risk` 是文字規則，並非官方風險或降雨機率分級。晴、陰或只有降雨機率資訊時保留 `UNKNOWN`；短暫雨為 `MEDIUM`，雷陣雨為 `HIGH`。

## Google Routes 交通路線

查詢淡江大學到臺北車站的大眾運輸路線，預留 600 秒緩衝：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from dotenv import load_dotenv; load_dotenv(); from api.services.tools import query_routes; import json; result = query_routes('新北市淡江大學', '臺北車站', travel_mode='TRANSIT', buffer_seconds=600); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

查詢開車路線：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from dotenv import load_dotenv; load_dotenv(); from api.services.tools import query_routes; import json; result = query_routes('新北市淡江大學', '臺北車站', travel_mode='DRIVE', buffer_seconds=600); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

Google Routes 查詢可能產生 API 費用，並需啟用相應服務與金鑰權限。

| 參數 | 說明 |
|---|---|
| `origin` | 起點地址或地名 |
| `destination` | 終點地址或地名 |
| `travel_mode` | `TRANSIT` 大眾運輸、`DRIVE` 開車、`WALK` 步行、`BICYCLE` 自行車、`TWO_WHEELER` 機動兩輪；實際可用性依來源與地區 |
| `departure_time` | 選填，含時區的出發時間 |
| `arrival_time` | 選填，含時區的抵達期限；目前僅支援 `TRANSIT` |
| `buffer_seconds` | 緩衝秒數，預設 600 秒 |

`departure_time` 與 `arrival_time` 只能擇一；省略時使用來源模組的目前時間查詢。指定時間另須符合來源模組限制。

成功時 `data` 是候選路線清單，可查看 `duration_seconds`、`distance_m`、`steps`、`transfer_count` 與 `recommended_departure_time`。沒有可用路線時，成功回傳空清單。

## TDX YouBike 即時車位

查詢新北市名稱或地址含有「淡江」的站點：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from dotenv import load_dotenv; load_dotenv(); from api.services.tools import query_youbike; import json; result = query_youbike('新北市', keyword='淡江'); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

查詢新北市全部站點，輸出會較長：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from dotenv import load_dotenv; load_dotenv(); from api.services.tools import query_youbike; import json; result = query_youbike('新北市'); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

| 參數 | 說明 |
|---|---|
| `city` | 縣市，例如新北市或臺北市 |
| `keyword` | 選填，依站點名稱或地址篩選 |

成功時 `data` 是站點清單，可查看 `station_name`、`available_rent_bikes`、`available_return_bikes`、`service_status`、`can_rent`、`can_return` 與來源更新時間。

未知營運狀態保留原始狀態碼，可借還判斷為 `null`；缺少車數也不視為零。沒有符合站點時，成功回傳空清單。

## OSM 附近設施

搜尋淡江大學附近 1,000 公尺內的銀行，最多回傳 10 筆：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from api.services.tools import query_places; import json; result = query_places('新北市淡江大學', '銀行', radius_m=1000, limit=10); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

搜尋附近名稱等資訊含「全聯」的超市：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -c "from api.services.tools import query_places; import json; result = query_places('新北市淡江大學', '超市', radius_m=1000, limit=10, keyword='全聯'); print(json.dumps(result, ensure_ascii=False, indent=2))"
```

| 參數 | 說明 |
|---|---|
| `address` | 搜尋中心地址或地名 |
| `place_type` | 例如超商、超市、餐廳、咖啡廳、銀行、藥局、醫院、公園 |
| `radius_m` | 搜尋半徑，1～5,000 公尺，預設 1,000 |
| `limit` | 最多回傳 1～100 筆，預設 10 |
| `keyword` | 選填，依名稱等資訊篩選 |

成功資料位於 `data.places`，可查看名稱、座標、`distance_m` 與 `opening_hours`。`opening_hours` 是原始營業規則文字，`is_open=null`，不代表已確認目前營業。

## 回應判讀與測試

| 欄位 | 用途 |
|---|---|
| `success` | 本次查詢及轉換是否成功 |
| `source` | `CWA`、`Google Routes`、`TDX`、`OSM` |
| `data_type` | `weather`、`route`、`youbike`、`place` |
| `fetched_at` | 本次查詢完成時間，包含時區 |
| `data` | 成功結果；失敗時為 `null` |
| `error` | 成功時為 `null`；失敗時含 `code` 與 `message` |

`null` 表示缺失或無法確定，不能當成零或正常。`source_updated_at` 是來源更新時間；若為 `null`，不能用 `fetched_at` 取代。

離線自動測試不呼叫外部 API：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 -m pytest api/tests/test_api_normalization.py api/tests/test_mcp_protocol.py -v
```

截至本次修正，預期為 `37 passed`。測試包含資料標準化，以及真正的 MCP 子程序握手和工具呼叫；真實金鑰及外部連線需用前面的查詢指令另行驗證。

啟動 MCP Server：

```powershell
& '.\.venv-mcp\Scripts\python.exe' -X utf8 api/mcp/mcp_server.py
```

Server 使用 stdio，啟動後等待 MCP 用戶端訊息屬正常行為，不會開啟網頁。工具名稱為 `query_weather`、`query_routes`、`query_youbike`、`query_places`。按 Ctrl+C 停止。

## 常見問題

- `UnicodeDecodeError: cp950`：使用本文件含 `-X utf8` 的安裝指令。
- `No module named pytest`：先確認套件安裝成功，再執行測試。
- `NOT_FOUND`：檢查地區、地址，或指定時間是否在預報範圍內。
- `INVALID_ARGUMENT`：檢查空白參數、時間時區、搜尋半徑與筆數。
- `UPSTREAM_ERROR`：檢查 `.env` 變數、服務權限及網路連線；此訊息不回傳可能含金鑰的原始例外。

需要協助時，可提供 `error.code` 與 `error.message`，不要提供 `.env` 或金鑰。
