"""OpenStreetMap(Overpass, 무료)으로 숙소 주변 역과 편의시설을 찾는다. 호텔당 1회만 호출한다.
Expedia 페이지 텍스트 파싱보다 훨씬 안정적이다."""
import json, math, urllib.parse, urllib.request
from net import ctx

URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

def _m(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(h))

def parse(data, lat, lng):
    stations, counts, nearest = {}, {"convenience": 0, "drugstore": 0, "supermarket": 0, "restaurant": 0}, {}
    for e in data.get("elements", []):
        t = e.get("tags", {}); c = e.get("center") or e
        if "lat" not in c: continue
        d = int(_m(lat, lng, c["lat"], c["lon"]))
        if t.get("railway") in ("station", "halt"):
            name = t.get("name:ko") or t.get("name:en") or t.get("name")
            if name and (name not in stations or d < stations[name]["meters"]):
                stations[name] = {"name": name, "meters": d, "walk_min": max(1, round(d * 1.25 / 80)), "operator": t.get("operator:en") or t.get("operator")}
            continue
        kind = ("convenience" if t.get("shop") == "convenience" else "drugstore" if t.get("shop") in ("chemist", "drugstore") or t.get("amenity") == "pharmacy"
                else "supermarket" if t.get("shop") == "supermarket" else "restaurant" if t.get("amenity") == "restaurant" else None)
        if kind:
            counts[kind] += 1; nearest[kind] = min(nearest.get(kind, 10**9), d)
    return {"stations": sorted(stations.values(), key=lambda s: s["meters"])[:5], "counts": counts, "nearest": nearest}

def nearby(lat, lng):
    q = f"""[out:json][timeout:25];(
nwr(around:900,{lat},{lng})["railway"~"^(station|halt)$"];
nwr(around:400,{lat},{lng})["shop"="convenience"];
nwr(around:600,{lat},{lng})["shop"~"^(chemist|drugstore)$"];nwr(around:600,{lat},{lng})["amenity"="pharmacy"];
nwr(around:600,{lat},{lng})["shop"="supermarket"];nwr(around:400,{lat},{lng})["amenity"="restaurant"];
);out center tags 600;"""
    for u in URLS:
        try:
            req = urllib.request.Request(u, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "stay-at/1.0"})
            return parse(json.load(urllib.request.urlopen(req, timeout=40, context=ctx())), lat, lng)
        except Exception as e: print("  (주변정보) Overpass 실패:", str(e)[:80])
    return None

def area_label(lat, lng):
    """Nominatim(OSM) 역지오코딩으로 '오사카시 기타구' 같은 동네 이름을 얻는다 (호텔당 1회)"""
    try:
        u = f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lng}&format=jsonv2&zoom=14&accept-language=ko"
        a = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "stay-at/1.0"}), timeout=20, context=ctx())).get("address", {})
        parts = [a.get("city") or a.get("town") or a.get("county"), a.get("city_district") or a.get("suburb") or a.get("quarter")]
        return " ".join(dict.fromkeys(p for p in parts if p)) or None
    except Exception as e: print("  (주변정보) 동네 이름 조회 실패:", str(e)[:80]); return None
