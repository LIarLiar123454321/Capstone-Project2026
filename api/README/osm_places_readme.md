地點經緯度查詢

from api.services.osm_places import geocode
result = geocode("新北市淡江大學")
print(result)


經緯度地點查詢

from api.services.osm_places import reverse_geocode
result = reverse_geocode(
    25.0478,
    121.5170
)
print(result)



座標附近超商

from api.services.osm_places import search_nearby

result = search_nearby(
    latitude=25.0478,
    longitude=121.5170,
    place_type="超商",
    radius_m=1000,
    limit=5
)

print(result)



地名查詢附近超市

from api.services.osm_places import search_nearby_by_address

result = search_nearby_by_address(
    address="新北市淡江大學",
    place_type="超市",
    radius_m=2000,
    limit=5
)

print(result)


查詢特定品牌

from api.services.osm_places import search_nearby_by_address

result = search_nearby_by_address(
    address="新北市淡江大學",
    place_type="超市",
    radius_m=2000,
    keyword="全聯",
    limit=5
)

print(result)