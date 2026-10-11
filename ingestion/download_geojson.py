import urllib.request
import json
import os

url = "https://raw.githubusercontent.com/codeforgermany/click_that_hood/main/public/data/sweden-counties.geojson"
output_path = os.path.join(os.path.dirname(__file__), "..", "data", "sveriges-lan.geojson")

print(f"Fetching GeoJSON from {url}...")
with urllib.request.urlopen(url) as response:
    data = json.loads(response.read().decode())

assert data.get("type") == "FeatureCollection", "Not a FeatureCollection"
features = data.get("features", [])
print(f"Found {len(features)} features.")

for feature in features:
    geom = feature.get("geometry", {})
    geom_type = geom.get("type")
    assert geom_type in ["Polygon", "MultiPolygon"], f"Unexpected geometry type {geom_type}"
    # Verify WGS84 by checking bounds (-180 to 180 for lon, -90 to 90 for lat)
    coords = geom.get("coordinates", [])
    
    def check_coords(c_list):
        if isinstance(c_list[0], (int, float)):
            lon, lat = c_list[0], c_list[1]
            assert -180 <= lon <= 180, f"Invalid longitude {lon}"
            assert -90 <= lat <= 90, f"Invalid latitude {lat}"
        else:
            for sub_list in c_list:
                check_coords(sub_list)
    
    check_coords(coords)

with open(output_path, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False)

print(f"Successfully saved validated GeoJSON to {output_path}")
