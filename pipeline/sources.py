"""수집 어댑터 모음. 사이트가 개편되면 이 파일의 셀렉터/정규식만 고친다."""
import json, os, random, re, urllib.parse as up, urllib.request
from dataclasses import dataclass, field
from math import asin, cos, radians, sin, sqrt
import pycountry
from rapidfuzz import fuzz

COUNTRIES = {c.name for c in pycountry.countries} | {getattr(c, "common_name", "") for c in pycountry.countries} \
    | {"South Korea", "Türkiye", "Hong Kong", "Taiwan", "Vietnam", "Russia"}
COUNTRIES.discard("")
KR = {"South Korea", "Korea", "Republic of Korea", "대한민국", "한국"}
GENERIC = {"hotel", "hotels", "the", "osaka", "japan", "inn", "by", "and", "호텔", "오사카"}

@dataclass
class Result:
    platform: str; url: str
    rating_all: float | None = None; count_all: int = 0
    rating_kr: float | None = None; count_kr: int = 0
    nations: list = field(default_factory=list); note: str = ""

def pause(page, a=900, b=2400): page.wait_for_timeout(random.randint(a, b))
def toks(s): return [w for w in re.findall(r"\w+", s.lower()) if w not in GENERIC]
def coverage(name, title):
    """호텔명 핵심 단어가 후보 제목에 얼마나 들어있나 (0~1). 1.0이어야 자동 채택."""
    nt, tt = toks(name), toks(title)
    return sum(any(fuzz.ratio(w, t) >= 88 for t in tt) for w in nt) / max(len(nt), 1)
def km(a, b):
    la1, lo1, la2, lo2 = map(radians, (*a, *b))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 12742 * asin(sqrt(h))

# ---------- Expedia: 링크 하나에서 호텔 정보 파싱 ----------
def resolve_expedia(page, url: str) -> dict:
    page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(4000)
    final, html, text = page.url, page.content(), page.inner_text("body")
    hid = re.search(r"\.h(\d+)\.Hotel-Information", final)
    slug = re.search(r"/([A-Za-z0-9-]+)\.h\d+\.Hotel-Information", final)
    h1 = page.query_selector("h1")
    name = (h1.inner_text().strip() if h1 else None) or (re.sub(r"^[A-Za-z]+-Hotels-", "", slug.group(1)).replace("-", " ") if slug else None)
    rating = re.search(r"(\d{1,2}\.\d)(?:\1)?\s*out of 10", text)          # 화면에 "9.69.6 out of 10"처럼 중복 출력됨
    count = re.search(r"See all ([\d,]+) reviews", text)
    geo = re.search(r"%7C(-?\d+\.\d+)%2C(-?\d+\.\d+)", html)               # 지도 마커 = 숙소 좌표
    imgs = list(dict.fromkeys(re.findall(r"https://images\.trvl-media\.com/lodging/[\w/]+\.jpg", html)))
    return {"expedia_id": hid and hid.group(1), "name": name, "rating": rating and float(rating.group(1)),
            "review_count": count and int(count.group(1).replace(",", "")), "lat_lng": geo and (float(geo.group(1)), float(geo.group(2))),
            "images": [u + "?impolicy=resizecrop&rw=1600&ra=fit" for u in imgs],
            "slug": (slug.group(1) if slug else f"hotel-{hid.group(1) if hid else 'x'}").lower()}

def korean_name(name: str) -> str | None:
    """선택: 로컬 LLM으로 한국어 표기 생성 (LLM_URL 설정 시)"""
    if not os.getenv("LLM_URL"): return None
    body = json.dumps({"model": os.getenv("LLM_MODEL", ""), "temperature": 0, "messages": [{"role": "user",
           "content": f"일본 호텔 '{name}'의 한국에서 통용되는 한국어 표기만 한 줄로 답하세요. 모르면 '?'만 답하세요."}]}).encode()
    try:
        req = urllib.request.Request(os.environ["LLM_URL"], body, {"Content-Type": "application/json"})
        out = json.load(urllib.request.urlopen(req, timeout=60))["choices"][0]["message"]["content"].strip()
        return None if out.startswith("?") else out
    except Exception: return None

# ---------- 후보 검색: 플랫폼별 셀렉터 대신 site: 웹검색 사용 ----------
def web_search(page, query: str, n: int = 8) -> list[dict]:
    page.goto("https://html.duckduckgo.com/html/?q=" + up.quote(query), wait_until="domcontentloaded"); pause(page)
    out = []
    for a in page.query_selector_all("a.result__a")[:n]:
        href = a.get_attribute("href") or ""; m = re.search(r"uddg=([^&]+)", href)
        out.append({"url": up.unquote(m.group(1)) if m else href, "title": a.inner_text().strip()})
    return out

def candidates(page, key: str, variants: list[str]) -> list[dict]:
    cfg, seen = PLATFORMS[key], {}
    for v in variants:
        for r in web_search(page, f'site:{cfg["site"]} {v}'):
            if re.search(cfg["pat"], r["url"]):
                u = r["url"].split("#")[0]
                s = max(coverage(x, r["title"]) for x in variants)
                if u not in seen or s > seen[u]["score"]: seen[u] = {"url": u, "title": r["title"], "score": round(s, 2)}
    return sorted(seen.values(), key=lambda c: -c["score"])

# ---------- 공통: JSON-LD(schema.org) 평점 ----------
def jsonld_rating(page):
    for s in page.query_selector_all('script[type="application/ld+json"]'):
        try: d = json.loads(s.inner_text())
        except Exception: continue
        for x in (d if isinstance(d, list) else d.get("@graph", [d])):
            ar = isinstance(x, dict) and x.get("aggregateRating")
            if ar:
                geo = x.get("geo") or {}
                return {"rating": round(float(ar["ratingValue"]) / float(ar.get("bestRating", 10)) * 10, 2),
                        "count": int(float(ar.get("reviewCount") or ar.get("ratingCount") or 0)),
                        "lat_lng": (float(geo["latitude"]), float(geo["longitude"])) if geo.get("latitude") else None}
    return None

def fetch_generic(key):
    def run(page, url, limit=0):
        page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(3500)
        ld = jsonld_rating(page)
        if not ld: return Result(key, url, note="JSON-LD 평점 없음: --debug로 HTML 확인 후 셀렉터 보강 필요")
        return Result(key, url, rating_all=ld["rating"], count_all=ld["count"], note=f"geo={ld['lat_lng']}")
    return run

def fetch_yeogi(page, url, limit=0):
    """여기어때 해외숙소: 투숙객이 모두 한국인 → 평점 전체를 한국인 평점으로 사용"""
    page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(3500)
    m = re.search(r"(\d{1,2}\.\d)\s*([\d,]+)\s*명 평가", page.inner_text("body"))
    if not m: return Result("yeogi", url, note="평점 문구 못 찾음: --debug로 확인")
    return Result("yeogi", url, rating_kr=float(m.group(1)), count_kr=int(m.group(2).replace(",", "")), note="한국 플랫폼 평점(플랫폼 간 직접 비교 주의)")

def fetch_booking(page, url, limit=300):
    """Booking 리뷰 목록 페이지를 넘기며 {국적, 점수}만 집계 (원문·이름 저장 안 함)"""
    m = re.search(r"/hotel/([a-z]{2})/([^/?.]+)", url); cc, slug = m.groups()
    rows, offset = [], 0
    while len(rows) < limit:
        page.goto(f"https://www.booking.com/reviewlist.en-gb.html?cc1={cc}&pagename={slug}&rows=25&offset={offset}&sort=f_recent_desc&type=total", wait_until="domcontentloaded"); pause(page, 1500, 3500)
        cards = page.query_selector_all('[data-testid="review-card"], li.review_list_new_item_block')
        if not cards: break
        for c in cards:
            txt = c.inner_text(); country = next((l.strip() for l in txt.splitlines() if l.strip() in COUNTRIES), None)
            s = re.search(r"Scored\s+(\d+(?:\.\d)?)", txt)
            if not s and (el := c.query_selector('[data-testid="review-score"]')): s = re.search(r"(\d+(?:\.\d)?)", el.inner_text())
            if country and s: rows.append((country, float(s.group(1))))
        offset += 25
    if not rows: return Result("booking", url, note="리뷰 카드 못 찾음: 차단/구조 변경 → --debug로 확인")
    kr = [s for c, s in rows if c in KR]; by = {}
    for c, s in rows: by.setdefault(c, []).append(s)
    avg = lambda xs: round(sum(xs) / len(xs), 2) if xs else None
    return Result("booking", url, rating_all=avg([s for _, s in rows]), count_all=len(rows), rating_kr=avg(kr), count_kr=len(kr),
                  nations=[{"country": c, "count": len(v), "avg_rating": avg(v)} for c, v in by.items()], note=f"최근 리뷰 표본 {len(rows)}건 기준")

PLATFORMS = {
    "booking": {"site": "booking.com/hotel", "pat": r"booking\.com/hotel/[a-z]{2}/[^/?]+\.html", "fetch": fetch_booking},
    "yeogi":   {"site": "yeogi.com/overseas-accommodations", "pat": r"yeogi\.com/overseas-accommodations/\d+", "fetch": fetch_yeogi},
    "trip":    {"site": "trip.com/hotels", "pat": r"trip\.com/hotels/.*detail", "fetch": fetch_generic("trip")},
    "yanolja": {"site": "yanolja.com", "pat": r"yanolja\.com/.+", "fetch": fetch_generic("yanolja")},   # 미검증: 야놀자(NOL) 해외숙소 URL 구조 확인 필요
}
