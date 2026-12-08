輸入(縣市,關鍵字)

from api.services.tdx_youbike import get_youbike
stations = get_youbike("新北市", "淡江大學")
print(stations)


座標500公尺內

from api.services.tdx_youbike import get_nearby_youbike

stations = get_nearby_youbike(
    city="新北市",
    latitude=25.175,
    longitude=121.450,
    radius_m=500,
    limit=5,
    purpose="rent"
)

print(stations)