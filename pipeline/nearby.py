"""OpenStreetMap(Overpass, 무료)으로 숙소 주변 역/편의시설을 찾고, Nominatim으로 나라·지역을 알아낸다. 호텔당 1회만 호출한다.
개수는 'out count'로 가볍게 받는다(예전 방식은 식당 수백 개를 통째로 받아 시간 초과가 났다)."""
import json, math, re, time, urllib.parse, urllib.request
from net import ctx

URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
NAMES = ["convenience", "drugstore", "pharmacy", "supermarket", "restaurant", "bar"]

def _m(a, b, c, d):
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(h))

def parse(data, lat, lng):
    stations, cnt = {}, []
    for e in data.get("elements", []):
        if e.get("type") == "count": cnt.append(int((e.get("tags") or {}).get("total", 0))); continue
        t = e.get("tags", {}); c = e.get("center") or e
        if "lat" not in c or t.get("railway") not in ("station", "halt"): continue
        d = int(_m(lat, lng, c["lat"], c["lon"])); name = t.get("name:ko") or t.get("name:en") or t.get("name")
        if name and (name not in stations or d < stations[name]["meters"]):
            stations[name] = {"name": name, "meters": d, "walk_min": max(1, round(d * 1.25 / 80)), "operator": t.get("operator:en") or t.get("operator")}
    c = dict(zip(NAMES, cnt + [0] * len(NAMES)))
    return {"stations": sorted(stations.values(), key=lambda s: s["meters"])[:5],
            "counts": {"convenience": c["convenience"], "drugstore": c["drugstore"] + c["pharmacy"], "supermarket": c["supermarket"], "restaurant": c["restaurant"], "bar": c["bar"]}}

def nearby(lat, lng):
    q = f"""[out:json][timeout:25];
nwr(around:900,{lat},{lng})["railway"~"^(station|halt)$"]->.st;.st out center tags 30;
nwr(around:400,{lat},{lng})["shop"="convenience"]->.a;.a out count;
nwr(around:600,{lat},{lng})["shop"~"^(chemist|drugstore)$"]->.b;.b out count;
nwr(around:600,{lat},{lng})["amenity"="pharmacy"]->.c;.c out count;
nwr(around:600,{lat},{lng})["shop"="supermarket"]->.d;.d out count;
nwr(around:400,{lat},{lng})["amenity"="restaurant"]->.e;.e out count;
nwr(around:150,{lat},{lng})["amenity"~"^(bar|pub|nightclub)$"]->.f;.f out count;"""
    for u in URLS:
        try:
            req = urllib.request.Request(u, data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "stay-at/1.0"})
            return parse(json.load(urllib.request.urlopen(req, timeout=70, context=ctx())), lat, lng)
        except Exception as e: print("  (주변정보) Overpass 실패:", str(e)[:80])
    return None

def _rev(lat, lng, lang):
    u = f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lng}&format=jsonv2&zoom=14&accept-language={lang}&addressdetails=1"
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "stay-at/1.0"}), timeout=25, context=ctx())).get("address", {})

def reverse_geo(lat, lng):
    """좌표 → 나라/지역. 예: 일본 / 오사카 (osaka). 수동으로 정하려면 collect의 --region, --region-slug, --country-code를 쓴다."""
    try: ko = _rev(lat, lng, "ko"); time.sleep(1.1); en = _rev(lat, lng, "en")
    except Exception as e: print("  (지역) 역지오코딩 실패:", str(e)[:80]); return None
    pick = lambda a: a.get("city") or a.get("town") or a.get("municipality") or a.get("county") or a.get("state") or a.get("province")
    cc, city_ko, city_en = (ko.get("country_code") or "").lower(), pick(ko), pick(en)
    if cc == "kr" and "제주" in ((ko.get("state") or "") + (city_ko or "")): region, slug = "제주도", "jeju"
    else:
        region = re.sub(r"(특별시|광역시|특별자치시|특별자치도|시|군|도|부|현)$", "", city_ko or "") or city_ko
        slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"(?i)\b(city|prefecture|province|-?si|-?gun|-?do)\b", "", city_en or "").lower()).strip("-")
    district = ko.get("city_district") or ko.get("suburb") or ko.get("quarter")
    return {"country_code": cc, "country": ko.get("country"), "region": region, "region_slug": slug or None, "city_en": re.sub(r"(?i)\s+(city|prefecture)$", "", city_en or "") or None,
            "place": " ".join(x for x in dict.fromkeys([city_ko, district]) if x) or None}
