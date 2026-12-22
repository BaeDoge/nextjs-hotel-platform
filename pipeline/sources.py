"""수집 어댑터 모음. 사이트가 개편되면 이 파일의 셀렉터/정규식만 고친다."""
import json, os, random, re, urllib.error, urllib.parse as up, urllib.request
from dataclasses import dataclass, field
from math import asin, cos, radians, sin, sqrt
import pycountry
from rapidfuzz import fuzz

COUNTRIES = {c.name for c in pycountry.countries} | {getattr(c, "common_name", "") for c in pycountry.countries} \
    | {"South Korea", "Türkiye", "Hong Kong", "Taiwan", "Vietnam", "Russia"}
COUNTRIES.discard("")
MIN_KR = 20   # 한국인 표본이 이보다 적으면 한국인 평점을 계산하지 않는다
KR = {"South Korea", "Korea", "Korea, Republic of", "Republic of Korea", "대한민국", "한국"}
HANGUL = re.compile(r"[\uac00-\ud7a3]")
GENERIC = {"hotel", "hotels", "the", "osaka", "japan", "inn", "by", "and", "호텔", "오사카"}

@dataclass
class Result:
    platform: str; url: str
    rating_all: float | None = None; count_all: int = 0
    rating_kr: float | None = None; count_kr: int = 0
    nations: list = field(default_factory=list); note: str = ""
    sample_all: float | None = None; sample_n: int = 0; kr_basis: str = ""   # 같은 표본 안의 전체 평균/표본 수/한국인 판별 근거
    texts: list = field(default_factory=list)   # [(한국인 여부, 점수10 또는 None, 후기 문장)] — 분석 후 버리고 JSON에는 저장하지 않는다
    diagnostics: dict = field(default_factory=dict)

class DiscoveryBlockedError(RuntimeError):
    """검색/발견 엔진 자체가 자동 접근을 차단했다."""


class PlatformBlockedError(RuntimeError):
    """실제 대상 플랫폼 페이지가 접근 제한 또는 챌린지를 반환했다."""


BLOCK_PAT = re.compile(
    r"captcha|access denied|are you a human|unusual traffic|verify you are|"
    r"pardon our interruption|bot or not|too many requests|forbidden|"
    r"your request has been blocked|you have been blocked|robot on the same network|"
    r"potential threats|security challenge|automated requests|"
    r"보안 확인|비정상적인 접근",
    re.I,
)


def looks_blocked(page):
    """봇 차단/캡차 페이지로 보이는지 제목과 본문 앞부분을 검사한다."""
    try:
        title = page.title() or ""
        body = page.inner_text("body", timeout=1500)[:1200]
        return bool(BLOCK_PAT.search(title + " " + body))
    except Exception:
        return False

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
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
HOTEL_URL = re.compile(r"\.h(\d+)\.Hotel-Information")
BLOCK_HINTS = ("bot or not", "access denied", "are you a human", "captcha", "verify you are")

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

def follow_redirects(url: str, hops: int = 8) -> str:
    """브라우저 없이 리다이렉트(Location 헤더)만 따라가 최종 호텔 URL을 얻는다. 호텔명/ID는 이 URL만으로 충분하다."""
    opener = urllib.request.build_opener(_NoRedirect)
    for _ in range(hops):
        if HOTEL_URL.search(url): return url
        try:
            opener.open(urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}), timeout=20); return url
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if e.code in (301, 302, 303, 307, 308) and loc: url = up.urljoin(url, loc)
            else: return url
        except Exception: return url
    return url

def name_from_url(u: str):
    m = re.search(r"/([A-Za-z0-9-]+)\.h(\d+)\.Hotel-Information", u)
    return (m.group(2), m.group(1).lower(), re.sub(r"^.*?-Hotels-", "", m.group(1)).replace("-", " ")) if m else (None, None, None)


CITY_SLUGS = {
    "seoul": ("South Korea", "kr", "Seoul", "서울"),
    "busan": ("South Korea", "kr", "Busan", "부산"),
    "incheon": ("South Korea", "kr", "Incheon", "인천"),
    "jeju": ("South Korea", "kr", "Jeju", "제주"),
    "tokyo": ("Japan", "jp", "Tokyo", "도쿄"),
    "osaka": ("Japan", "jp", "Osaka", "오사카"),
    "kyoto": ("Japan", "jp", "Kyoto", "교토"),
    "fukuoka": ("Japan", "jp", "Fukuoka", "후쿠오카"),
    "sapporo": ("Japan", "jp", "Sapporo", "삿포로"),
    "nagoya": ("Japan", "jp", "Nagoya", "나고야"),
    "yokohama": ("Japan", "jp", "Yokohama", "요코하마"),
    "hong-kong": ("Hong Kong", "hk", "Hong Kong", "홍콩"),
    "taipei": ("Taiwan", "tw", "Taipei", "타이베이"),
    "bangkok": ("Thailand", "th", "Bangkok", "방콕"),
    "singapore": ("Singapore", "sg", "Singapore", "싱가포르"),
    "new-york": ("United States", "us", "New York", "뉴욕"),
    "los-angeles": ("United States", "us", "Los Angeles", "로스앤젤레스"),
    "san-francisco": ("United States", "us", "San Francisco", "샌프란시스코"),
    "london": ("United Kingdom", "gb", "London", "런던"),
    "paris": ("France", "fr", "Paris", "파리"),
}


def location_from_expedia_slug(slug: str | None) -> dict:
    """Infer a conservative city hint from Expedia's '<city>-hotels-<property>' slug."""
    value = str(slug or "").strip().lower()
    match = re.match(r"^(.+?)-hotels-", value)
    if not match:
        return {}
    city_slug = match.group(1)
    known = CITY_SLUGS.get(city_slug)
    if known:
        country, country_code, city_en, city_ko = known
        return {
            "country": country,
            "country_code": country_code,
            "city_en": city_en,
            "city_ko": city_ko,
            "region": city_ko,
            "region_slug": city_slug,
            "source": "expedia_slug",
        }
    return {
        "city_en": city_slug.replace("-", " ").title(),
        "region_slug": re.sub(r"[^a-z0-9]+", "-", city_slug).strip("-"),
        "source": "expedia_slug",
    }

def resolve_expedia(page, url: str) -> dict:
    # Resolve the affiliate redirect with the existing lightweight redirect
    # helper, then open the resolved hotel detail URL in the persistent Chrome.
    # The Chrome browser still loads the real property page and collects its data.
    final = follow_redirects(url)
    redirect_resolved = bool(HOTEL_URL.search(final))
    hid, slug, name = name_from_url(final)
    info = {
        "expedia_id": hid,
        "name": name,
        "rating": None,
        "review_count": None,
        "lat_lng": None,
        "images": [],
        "slug": slug,
        "final_url": final,
        "redirect_resolved": redirect_resolved,
        "blocked": False,
        "error": None,
    }
    try:
        response = page.goto(
            final,
            wait_until="domcontentloaded",
            timeout=60000,
        )
        page.wait_for_timeout(4000)
        if not HOTEL_URL.search(page.url):
            try:
                page.wait_for_url(HOTEL_URL, timeout=20000)
            except Exception:
                pass

        info["final_url"] = page.url
        response_status = response.status if response else None
        resolved_id, resolved_slug, resolved_name = name_from_url(page.url)
        if resolved_id:
            info.update(
                expedia_id=resolved_id,
                slug=resolved_slug,
                name=resolved_name,
            )
        html, text = page.content(), page.inner_text("body")
        title = page.title() or ""
        info["http_status"] = response_status
        info["page_title"] = title[:180]
        info["blocked"] = (
            response_status in (403, 429)
            or looks_blocked(page)
            or bool(BLOCK_PAT.search(title + " " + text[:1200]))
            or any(h in title.lower() or h in text[:1200].lower() for h in BLOCK_HINTS)
        )
        info["page_text"] = "" if info["blocked"] else text[:60000]
        if not info["blocked"]:
            h1 = page.query_selector("h1")
            if h1 and h1.inner_text().strip():
                info["name"] = h1.inner_text().strip()
            rating = re.search(r"(\d{1,2}\.\d)(?:\1)?\s*out of 10", text)
            count = re.search(r"See all ([\d,]+) reviews", text)
            geo = re.search(r"%7C(-?\d+\.\d+)%2C(-?\d+\.\d+)", html)
            imgs = list(dict.fromkeys(re.findall(
                r"https://images\.trvl-media\.com/lodging/[\w/]+\.jpg",
                html,
            )))
            info.update(
                rating=rating and float(rating.group(1)),
                review_count=count and int(count.group(1).replace(",", "")),
                lat_lng=geo and (float(geo.group(1)), float(geo.group(2))),
                images=[
                    image + "?impolicy=resizecrop&rw=1600&ra=fit"
                    for image in imgs
                    if info["expedia_id"] and f"/{info['expedia_id']}/" in image
                ],
            )
    except Exception as exc:
        info["error"] = str(exc)
        info["final_url"] = getattr(page, "url", final)
        resolved_id, resolved_slug, resolved_name = name_from_url(info["final_url"])
        if resolved_id:
            info.update(
                expedia_id=resolved_id,
                slug=resolved_slug,
                name=resolved_name,
            )
    return info

def korean_name(name: str) -> str | None:
    """선택: 로컬 LLM으로 해외 호텔의 한국어 통용 표기를 생성한다."""
    if not os.getenv("LLM_URL"):
        return None
    body = json.dumps({
        "model": os.getenv("LLM_MODEL", ""),
        "temperature": 0,
        "messages": [{
            "role": "user",
            "content": (
                f"해외 호텔 '{name}'의 한국 예약 사이트와 지도에서 통용되는 한국어 호텔명을 답하세요. "
                "브랜드명과 지명은 한국에서 쓰는 표기를 사용하고, 설명 없이 검색에 쓸 이름만 한 줄로 답하세요. "
                "공식 한국어 이름이 불확실하면 자연스러운 음역을 사용하세요."
            ),
        }],
    }, ensure_ascii=False).encode()
    try:
        req = urllib.request.Request(
            os.environ["LLM_URL"],
            body,
            {"Content-Type": "application/json"},
        )
        out = json.load(urllib.request.urlopen(req, timeout=60))["choices"][0]["message"]["content"].strip()
        out = out.splitlines()[0].strip().strip('"').strip("'")
        return None if not out or out.startswith("?") else out
    except Exception:
        return None


def korean_name_variants(name: str, slug: str | None = None) -> list[str]:
    """Return Korean search aliases, including curated names for common branded properties."""
    aliases: list[str] = []

    def add(value: str | None) -> None:
        value = re.sub(r"\s+", " ", str(value or "")).strip(" \t,.-")
        if value and value.casefold() != name.casefold() and value not in aliases:
            aliases.append(value)

    add(korean_name(name))

    folded = f"{name} {slug or ''}".casefold()
    if "shilla" in folded and "stay" in folded and "yeoksam" in folded:
        # Official Korean branding is "신라스테이 역삼"; also include the Gangnam wording.
        add("신라스테이 역삼")
        add("신라스테이 강남 역삼")
        add("신라 스테이 강남 역삼")

    token_map = {
        "shilla": "신라", "stay": "스테이", "yeoksam": "역삼", "gangnam": "강남",
        "seoul": "서울", "hotel": "호텔", "lotte": "롯데", "city": "시티",
        "tokyo": "도쿄", "osaka": "오사카", "kyoto": "교토", "fukuoka": "후쿠오카",
        "busan": "부산", "incheon": "인천", "jeju": "제주",
    }
    tokens = re.findall(r"[A-Za-z0-9]+", name)
    translated = [token_map.get(token.casefold(), "") for token in tokens]
    fallback = " ".join(token for token in translated if token)
    if fallback:
        add(fallback)
        add(re.sub(r"신라\s+스테이", "신라스테이", fallback))
    return aliases

# ---------- 후보 검색: 플랫폼별 셀렉터 대신 site: 웹검색 사용 ----------
def web_search(page, query: str, n: int = 8) -> list[dict]:
    page.goto("https://html.duckduckgo.com/html/?q=" + up.quote(query), wait_until="domcontentloaded"); pause(page, 2500, 5000)
    out = []
    for a in page.query_selector_all("a.result__a")[:n]:
        href = a.get_attribute("href") or ""; m = re.search(r"uddg=([^&]+)", href)
        out.append({"url": up.unquote(m.group(1)) if m else href, "title": a.inner_text().strip()})
    return out

def candidates(
    page,
    key: str,
    variants: list[str],
    city_words: list[str] | None = None,
) -> list[dict]:
    """Search every English/Korean alias, adding a known city to each query."""
    cfg, seen = PLATFORMS[key], {}
    city = next((str(value).strip() for value in (city_words or []) if str(value).strip()), "")
    for variant in variants:
        query = f'site:{cfg["site"]} "{variant}"'
        if city and city.casefold() not in variant.casefold():
            query += f' "{city}"'
        found = web_search(page, query)
        # Check even when the search page returned zero result anchors.
        # A search-engine challenge is not a target-platform block.
        if looks_blocked(page):
            raise DiscoveryBlockedError("검색엔진 접근 제한")
        for item in found:
            if re.search(cfg["pat"], item["url"]):
                url = item["url"].split("#")[0]
                score = max(coverage(alias, item["title"]) for alias in variants)
                if url not in seen or score > seen[url]["score"]:
                    seen[url] = {
                        "url": url,
                        "title": item["title"],
                        "score": round(score, 2),
                        "search_variant": variant,
                    }
    return sorted(seen.values(), key=lambda item: -item["score"])

def _alias_score(alias: str, text: str) -> float:
    score = coverage(alias, text)
    if HANGUL.search(alias):
        # Korean pages can omit one locality token ("신라스테이 강남" vs "신라스테이 역삼").
        return score
    return score


def verify_candidates(
    page,
    cands: list[dict],
    name: str,
    top: int = 5,
    city_words=(),
    name_variants: list[str] | None = None,
):
    """Record page access separately from hotel-name and city verification."""
    expected_cities = [str(w).strip() for w in city_words if str(w).strip()]
    expected_names = list(dict.fromkeys([name] + [v for v in (name_variants or []) if v]))
    for candidate in cands[:top]:
        try:
            response = page.goto(candidate["url"], wait_until="domcontentloaded")
            page.wait_for_timeout(1800)
            status_code = response.status if response else None
            if status_code in (403, 429) or looks_blocked(page):
                candidate["verification"] = {
                    "page_accessible": False,
                    "blocked": True,
                    "http_status": status_code,
                    "reason": "target_platform_block",
                }
                raise PlatformBlockedError(
                    "대상 플랫폼 검증 단계 접근 제한"
                    + (f" (HTTP {status_code})" if status_code else "")
                )
            if status_code is not None and status_code >= 500:
                candidate["verification"] = {
                    "page_accessible": False,
                    "error": "http_server_error",
                    "http_status": status_code,
                    "reason": "server_error",
                }
                continue

            page_title = page.title() or ""
            final_url = getattr(page, "url", candidate["url"])
            final_path = up.urlparse(final_url).path.casefold()
            auth_redirect = bool(re.search(
                r"/(?:account/)?(?:sign[\w-]*in|login|auth)(?:/|$)",
                final_path,
            ))
            if auth_redirect:
                candidate["verification"] = {
                    "page_accessible": False,
                    "site_accessible": status_code is None or 200 <= status_code < 400,
                    "authentication_required": True,
                    "http_status": status_code,
                    "final_url": final_url,
                    "page_title": page_title[:180],
                    "reason": "authentication_required",
                }
                continue

            body = page.inner_text("body")[:8000]
            head = page_title + " " + body
            name_scores = {
                alias: round(_alias_score(alias, head), 3)
                for alias in expected_names
            }
            matched_alias = max(name_scores, key=name_scores.get) if name_scores else ""
            name_score = name_scores.get(matched_alias, 0.0)
            threshold = 0.60 if HANGUL.search(matched_alias) else 0.80
            name_ok = name_score >= threshold
            head_folded = head.casefold()
            matched_city = next(
                (city for city in expected_cities if city.casefold() in head_folded),
                None,
            )
            city_ok = not expected_cities or matched_city is not None
            candidate["verification"] = {
                "page_accessible": status_code is None or 200 <= status_code < 400,
                "http_status": status_code,
                "final_url": getattr(page, "url", candidate["url"]),
                "page_title": page_title[:180],
                "name_match": name_ok,
                "name_score": name_score,
                "matched_name_variant": matched_alias,
                "city_match": city_ok,
                "matched_city": matched_city,
                "city_check_skipped": not bool(expected_cities),
                "reason": (
                    "matched" if name_ok and city_ok
                    else "city_mismatch" if name_ok and not city_ok
                    else "name_mismatch"
                ),
            }
            if name_ok and city_ok:
                return candidate
        except PlatformBlockedError:
            raise
        except Exception as exc:
            candidate["verification"] = {
                "page_accessible": False,
                "error": type(exc).__name__,
                "reason": "navigation_or_page_error",
            }
            continue
    return None


def rejected_location_platforms(queue: dict) -> list[str]:
    """Return platforms with same-name candidates rejected because their city did not match."""
    rejected = []
    for platform, candidates_for_platform in (queue or {}).items():
        checks = [
            candidate.get("verification")
            for candidate in candidates_for_platform
            if isinstance(candidate, dict) and isinstance(candidate.get("verification"), dict)
        ]
        if checks and any(check.get("name_match") and not check.get("city_match") for check in checks):
            rejected.append(platform)
    return rejected


def ko_from_title(title: str) -> str:
    name = re.split(r"\s*(?:,|\||예약| - )", title)[0].strip()
    return re.sub(r"\s*(?:사진|리뷰|후기|가격|특가|최저가|할인)(?:\s.*)?$", "", name).strip()

# ---------- 공통: JSON-LD(schema.org) 평점 ----------
def jsonld_rating(page, best=10):
    for s in page.query_selector_all('script[type="application/ld+json"]'):
        try: d = json.loads(s.inner_text())
        except Exception: continue
        for x in (d if isinstance(d, list) else d.get("@graph", [d])):
            ar = isinstance(x, dict) and x.get("aggregateRating")
            if ar:
                geo = x.get("geo") or {}
                return {"rating": round(float(ar["ratingValue"]) / (10.0 if float(ar["ratingValue"]) > float(ar.get("bestRating", best)) else float(ar.get("bestRating", best))) * 10, 2),
                        "count": int(float(ar.get("reviewCount") or ar.get("ratingCount") or 0)),
                        "lat_lng": (float(geo["latitude"]), float(geo["longitude"])) if geo.get("latitude") else None}
    return None

def next_data_rating(page, scale):
    el = page.query_selector("script#__NEXT_DATA__")
    if not el: return None
    try: data = json.loads(el.text_content())
    except Exception: return None
    for d in _walk(data):
        for k in ("ratingValue", "averageRating", "overallScore"):
            v = _num(d.get(k))
            c = next((_num(d.get(ck)) for ck in ("reviewCount", "ratingCount", "totalReviews", "reviewsCount") if _num(d.get(ck))), None)
            if v and 0 < v <= scale and c: return {"rating": round(v / scale * 10, 2), "count": int(c), "lat_lng": None}
    return None

def text_rating(page, scale):
    """마지막 수단: 본문에서 '4.7 (1,234 reviews)' 형태를 찾는다 (추정이므로 note에 표시)"""
    m = re.search(r"(\d\.\d)\s*(?:/\s*\d+)?\s*\(?\s*([\d,]+)\s*(?:reviews?|ratings?|후기|리뷰|개의 후기)", page.inner_text("body"), re.I)
    if not m or float(m.group(1)) > scale: return None
    return {"rating": round(float(m.group(1)) / scale * 10, 2), "count": int(m.group(2).replace(",", "")), "lat_lng": None}

def fetch_generic(key, scale=10, korean=False, collect_reviews=True):
    """평점과 리뷰 본문을 각각 시도한다. 본문 수집은 중복 실행하지 않도록 선택할 수 있다."""
    def run(page, url, limit=300):
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_timeout(2500)
        ld = jsonld_rating(page, scale) or next_data_rating(page, scale) or text_rating(page, scale)
        if ld:
            fields = (
                dict(rating_kr=ld["rating"], count_kr=ld["count"])
                if korean else dict(rating_all=ld["rating"], count_all=ld["count"])
            )
            base = Result(key, url, note=f"원 만점 {scale}점 기준 환산", **fields)
        else:
            base = Result(key, url, note="페이지 접근 확인; 집계 평점 데이터는 찾지 못함")
        if not collect_reviews:
            return base
        sample = sample_reviews(page, url, scale, limit or 200, key)
        return merge_sample(base, sample)
    return run

def fetch_yeogi(page, url, limit=0):
    """여기어때 해외숙소: 투숙객이 모두 한국인 → 평점 전체를 한국인 평점으로 사용"""
    page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(3500)
    t = page.inner_text("body")
    m = re.search(r"(\d{1,2}\.\d)\s*([\d,]+)\s*명 평가", t) or re.search(r"(\d{1,2}\.\d)\D{0,12}([\d,]{2,})\s*(?:명|건|개)?\s*(?:평가|후기|리뷰)", t)
    if m: base = Result("yeogi", url, rating_kr=float(m.group(1)), count_kr=int(m.group(2).replace(",", "")), note="한국 플랫폼 평점")
    else: base = Result("yeogi", url, note="평점 문구 못 찾음(후기 텍스트만 시도): " + " / ".join([l.strip() for l in t.splitlines() if re.search(r"평가|후기|리뷰|평점", l)][:3]))
    s = sample_reviews(page, url, 0, limit or 200, "yeogi", all_ko=True)       # 점수 척도는 자동 판별(5점이면 10점으로 환산)
    base.texts = s["texts"]; base.diagnostics = s.get("diagnostics", {}); base.note += f" | 후기 텍스트 {len(s['texts'])}건 수집"
    return base

DEBUG_DIR = None   # collect.py가 --debug일 때 폴더(Path)를 지정

def cname(code: str) -> str:
    if code.upper() == "KR": return "South Korea"
    c = pycountry.countries.get(alpha_2=code.upper())
    return (getattr(c, "common_name", None) or c.name) if c else code

def _walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values(): yield from _walk(v)
    elif isinstance(o, list):
        for v in o: yield from _walk(v)

def _num(x):
    x = x.get("score") if isinstance(x, dict) else x
    try: return float(x)
    except (TypeError, ValueError): return None

def _json_rows(captured):
    """Booking 프론트가 부르는 JSON 응답에서 {국가, 점수}를 재귀로 찾는다 (DOM보다 구조 변경에 덜 민감)"""
    rows = {}
    for _, data in captured:
        for d in _walk(data):
            gd = d["guestDetails"] if isinstance(d.get("guestDetails"), dict) else d
            code, nm, sc = gd.get("countryCode") or gd.get("guestCountryCode"), gd.get("countryName"), _num(d.get("reviewScore"))
            if sc is not None and (code or nm): rows[json.dumps(d, sort_keys=True, default=str)] = (cname(code) if code else nm, sc, _body(d))
    return [(k, (v[0], v[1]), v[2]) for k, v in rows.items()]

def _dom_rows(page):
    out = []
    for c in page.query_selector_all('[data-testid="review-card"], li.review_list_new_item_block'):
        txt = c.inner_text(); country = next((l.strip() for l in txt.splitlines() if l.strip() in COUNTRIES), None)
        m = re.search(r"Scored\s+(\d+(?:\.\d)?)", txt)
        if not m and (el := c.query_selector('[data-testid="review-score"]')): m = re.search(r"(\d+(?:\.\d)?)", el.inner_text())
        if country and m: out.append((txt, (country, float(m.group(1))), re.sub(r"\s+", " ", txt)[:600]))
    return out

def fetch_booking(page, url, limit=300):
    """호텔 페이지의 명시적 리뷰 버튼을 열고 JSON 응답의 국가/점수/본문을 집계한다."""
    captured, allcap, seen, rows = [], [], set(), []
    ld = None
    btexts = []
    review_control = None
    response_status = None

    def on_resp(response):
        try:
            if "json" in (response.headers.get("content-type") or "") and (
                "graphql" in response.url or "review" in response.url.lower()
            ):
                captured.append((response.url, response.json()))
        except Exception:
            pass

    page.on("response", on_resp)
    try:
        navigation = page.goto(url.split("?")[0] + "?lang=en-us", wait_until="domcontentloaded")
        response_status = navigation.status if navigation else None
        pause(page, 2000, 3000)
        ld = jsonld_rating(page, 10)
        try:
            page.locator("#onetrust-accept-btn-handler").click(timeout=2500)
        except Exception:
            pass
        captured.clear()

        controls = (
            ("testid", page.locator('[data-testid="fr-read-all-reviews"]')),
            ("button", page.get_by_role(
                "button",
                name=re.compile(r"^(?:read|see) all(?: [\d,]+)? reviews?$|^guest reviews$", re.I),
            )),
            ("link", page.get_by_role(
                "link",
                name=re.compile(r"^(?:read|see) all reviews(?: [\d,]+)?$", re.I),
            )),
        )
        for kind, locator in controls:
            try:
                if locator.count() and locator.first.is_visible() and locator.first.is_enabled():
                    locator.first.click(timeout=3500)
                    review_control = kind
                    break
            except Exception:
                continue

        for _ in range(limit // 10 + 3):
            pause(page, 1200, 2000)
            new = _json_rows(captured) or _dom_rows(page)
            allcap += captured
            captured.clear()
            added = [(key, value, text) for key, value, text in new if key not in seen]
            seen.update(key for key, _, _ in added)
            rows += [value for _, value, _ in added]
            btexts += [(value[0] in KR, value[1], text) for _, value, text in added]
            if len(rows) >= limit:
                break
            nxt = page.locator('button[aria-label="Next page"]')
            try:
                if not nxt.count() or not nxt.first.is_visible() or not nxt.first.is_enabled():
                    break
                nxt.first.click(timeout=2500)
            except Exception:
                break
    finally:
        page.remove_listener("response", on_resp)

    diagnostics = {
        "page_accessible": response_status is None or 200 <= response_status < 400,
        "http_status": response_status,
        "final_url": page.url,
        "page_title": (page.title() or "")[:180],
        "review_control_clicked": review_control,
        "json_responses": len(allcap),
        "review_objects_with_score": sum(
            1 for _, data in allcap for obj in _walk(data)
            if _num(obj.get("reviewScore")) is not None
        ),
        "parsed_review_rows": len(rows),
    }
    if not rows:
        if DEBUG_DIR:
            (DEBUG_DIR / "booking_responses.json").write_text(
                json.dumps([[url, str(data)[:3000]] for url, data in allcap], ensure_ascii=False, indent=1),
                encoding="utf-8",
            )
        return Result(
            "booking",
            url,
            note="페이지 접근은 됐으나 리뷰 응답/본문 추출 결과가 없습니다.",
            diagnostics=diagnostics,
        )

    kr = [score for country, score in rows if country in KR]
    by = {}
    for country, score in rows:
        by.setdefault(country, []).append(score)
    avg = lambda values: round(sum(values) / len(values), 2) if values else None
    return Result(
        "booking",
        url,
        texts=btexts[:400],
        rating_all=(ld["rating"] if ld else avg([score for _, score in rows])),
        count_all=(ld["count"] if ld else len(rows)),
        sample_all=avg([score for _, score in rows]),
        sample_n=len(rows),
        kr_basis="country",
        rating_kr=avg(kr) if len(kr) >= MIN_KR else None,
        count_kr=len(kr),
        nations=[
            {"country": country, "count": len(values), "avg_rating": avg(values)}
            for country, values in by.items()
        ],
        note=f"리뷰 표본 {len(rows)}건 기준" + (
            "" if len(kr) >= MIN_KR else f", 한국인 {len(kr)}건(표본 부족으로 평점 제외)"
        ),
        diagnostics=diagnostics,
    )

def _yanolja_rating(page, url):
    """야놀자(NOL) 해외숙소: 투숙객이 한국인 → 평점을 한국인 평점으로 사용 (구조 미검증: 실패 시 --debug HTML 필요)"""
    page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(4000)
    ld = jsonld_rating(page)
    if ld: return Result("yanolja", url, rating_kr=ld["rating"], count_kr=ld["count"], note="한국 플랫폼 평점(JSON-LD)")
    m = re.search(r"(\d{1,2}\.\d)\s*(?:/\s*10)?[\s\S]{0,24}?\(?([\d,]+)\s*(?:개|건)?\s*(?:의\s*)?(?:후기|리뷰|평가)", page.inner_text("body"))
    if not m: return Result("yanolja", url, note="평점 문구 못 찾음: --debug HTML 확인")
    return Result("yanolja", url, rating_kr=float(m.group(1)), count_kr=int(m.group(2).replace(",", "")), note="한국 플랫폼 평점(본문 추정, 척도 확인 필요)")

MIN_SAMPLE = 50   # 리뷰 표본이 이보다 적으면 표본 평균 대신 공식 평점을 그대로 쓴다

def _agoda_rows(captured):
    rows = {}
    for _, data in captured:
        for d in _walk(data):
            ri, sc = d.get("reviewerInfo"), _num(d.get("rating"))
            if isinstance(ri, dict) and ri.get("countryName") and sc is not None: rows[json.dumps(d, sort_keys=True, default=str)] = (ri["countryName"], sc)
    return list(rows.items())

def fetch_agoda(page, url, limit=300):
    """Agoda: 평점은 JSON-LD(10점). 리뷰어 국적은 화면이 부르는 리뷰 JSON(reviewerInfo.countryName)을 가로채고,
    그 요청을 그대로 재생하며 page 번호만 올려 표본을 모은다 (국적 부분은 구조 미검증)"""
    base = fetch_generic("agoda", 10, collect_reviews=False)(page, url)
    captured, allcap, seen, rows, req = [], [], set(), [], {}
    def on_resp(r):
        try:
            if r.status in (403, 429) and "review" in r.url.lower():
                blocked_responses.append({"status": r.status, "url": r.url[:500]})
            if "json" in (r.headers.get("content-type") or "") and "review" in r.url.lower():
                d = r.json(); captured.append((r.url, d))
                if r.request.method == "POST" and "reviewerInfo" in json.dumps(d): req.setdefault("r", (r.url, r.request.post_data))
        except Exception: pass
    def absorb(new):
        added = [(k, v) for k, v in new if k not in seen]; seen.update(k for k, _ in added); rows.extend(v for _, v in added); return len(added)
    page.on("response", on_resp)
    response_status = None
    scroll_steps = 0
    blocked_responses = []
    try:
        navigation = page.goto(url.split("#")[0], wait_until="domcontentloaded")
        response_status = navigation.status if navigation else None
        pause(page, 2200, 3200)
        for _ in range(6):                                   # 스크롤하면 리뷰 영역이 첫 응답을 부른다
            page.mouse.wheel(0, 2500)
            scroll_steps += 1
            pause(page, 1200, 2200)
            absorb(_agoda_rows(captured)); allcap += captured; captured.clear()
            if "r" in req: break
        if "r" in req:
            u, body = req["r"]
            try: b = json.loads(body)
            except Exception: b = None
            key = next((k for k in ("page", "pageNumber", "pageIndex") if isinstance(b, dict) and k in b), None)
            for n in (range(int(b[key]) + 1, int(b[key]) + 40) if key else []):
                if len(rows) >= limit: break
                data = page.evaluate("async ([u, b]) => { const r = await fetch(u, {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(b), credentials: 'include'}); return r.ok ? await r.json() : null; }", [u, {**b, key: n}])
                if not data:
                    break
                allcap.append((u, data, "POST", json.dumps({**b, key: n})))
                if not absorb(_agoda_rows([(u, data)])):
                    break
                pause(page, 700, 1500)
    finally: page.remove_listener("response", on_resp)
    kr = [sc for c, sc in rows if c in KR]
    parsed_reviews = _reviews_from(allcap, 10, False)
    base.texts = [(value[0], value[1], value[3]) for _, value in parsed_reviews if value[3]]
    diagnostics = {
        "page_accessible": response_status is None or 200 <= response_status < 400,
        "http_status": response_status,
        "final_url": page.url,
        "page_title": (page.title() or "")[:180],
        "json_responses": len(allcap),
        "nationality_rating_rows": len(rows),
        "review_objects_with_body": len(parsed_reviews),
        "parsed_review_rows": len(base.texts),
        "scroll_steps": scroll_steps,
        "blocked_responses": blocked_responses,
        "request_replay_available": bool(req.get("r")),
    }
    base.diagnostics = diagnostics
    if len(rows) < MIN_SAMPLE:
        if DEBUG_DIR: (DEBUG_DIR / "agoda_responses.json").write_text(json.dumps({"request": req.get("r"), "responses": [[u, str(d)[:3000]] for u, d in allcap]}, ensure_ascii=False, indent=1), encoding="utf-8")
        base.note += f" | 리뷰어 국적 표본 {len(rows)}건(한국인 {len(kr)}건), 후기 텍스트 {len(base.texts)}건"; return base
    by = {}
    for c, sc in rows: by.setdefault(c, []).append(sc)
    avg = lambda xs: round(sum(xs) / len(xs), 2) if xs else None
    return Result("agoda", url, rating_all=(base.rating_all or avg([sc for _, sc in rows])), count_all=(base.count_all or len(rows)), sample_all=avg([sc for _, sc in rows]), sample_n=len(rows), kr_basis="country", rating_kr=avg(kr) if len(kr) >= MIN_KR else None, count_kr=len(kr),
                  nations=[{"country": c, "count": len(v), "avg_rating": avg(v)} for c, v in by.items()],
                  texts=base.texts,
                  diagnostics=diagnostics,
                  note=f"리뷰 표본 {len(rows)}건 기준(공식 {base.rating_all}/{base.count_all}건), 후기 텍스트 {len(base.texts)}건" + ("" if len(kr) >= MIN_KR else f", 한국인 {len(kr)}건(표본 부족으로 평점 제외)"))

# ---------- 플랫폼 공통 리뷰 표본 수집: 화면이 부르는 JSON에서 리뷰({점수, 국적/언어/본문})를 찾아 한국인/전체로 나눈다 ----------
SCORE_KEYS = ("reviewScore", "rating", "ratingValue", "score", "overallScore", "ratingScore", "reviewScoreWithDescription")
TEXT_KEYS = ("text", "reviewText", "content", "comment", "comments", "reviewComments", "reviewBody", "body", "title", "reviewTitle", "positiveText", "negativeText", "positive", "negative")
LANG_KEYS = ("language", "lang", "reviewLanguage", "languageCode", "originalLanguage", "locale")
COUNTRY_KEYS = ("countryCode", "countryName", "country", "nationality", "guestCountry", "reviewerCountry")

def _find(d, keys):
    for k, v in d.items():
        if k in keys and isinstance(v, (str, int)) and str(v).strip(): return str(v)
    for v in d.values():
        if isinstance(v, dict):
            for k, x in v.items():
                if k in keys and isinstance(x, (str, int)) and str(x).strip(): return str(x)
    return None

def _body(d):
    """리뷰 본문: 직접 필드 + 한 단계 안쪽 필드(예: textDetails.positiveText)에서 본문 후보를 모은다 (제목 제외)"""
    ok = lambda k, v: k in TEXT_KEYS and k not in ("title", "reviewTitle") and isinstance(v, str)
    parts = [v for k, v in d.items() if ok(k, v)]
    for v in d.values():
        if isinstance(v, dict): parts += [x for k, x in v.items() if ok(k, x)]
    return " ".join(parts)

def _score10(d, scale):
    for k in SCORE_KEYS:
        v = d.get(k)
        if isinstance(v, dict): v = v.get("value", v.get("score"))
        den = scale
        if isinstance(v, str):                                   # Expedia 형식: "10/10", "9/10"
            m = re.match(r"\s*(\d+(?:\.\d+)?)\s*(?:/\s*(\d+(?:\.\d+)?))?", v)
            if not m: continue
            v, den = m.group(1), (float(m.group(2)) if m.group(2) else scale)
        try: x = float(v)
        except (TypeError, ValueError): continue
        if 0 < x <= (den or 10): return x / den * 10 if den else x
    return None

def _reviews_from(captured, scale, all_ko=False):
    """한국인 판별 우선순위: ① 리뷰어 국적 필드 ② 언어 필드 ③ 본문에 한글이 있는지(번역 노출 시 부정확)"""
    out = {}
    for c in captured:
        data = c[1]
        for d in _walk(data):
            s = _score10(d, scale)
            if s is None: continue
            body = txt = _body(d)
            if len(body) < 8: continue   # 제목만 있는 요약 객체(예: {"rating": 9.6, "title": "Exceptional"})는 리뷰가 아니다
            country, lang = _find(d, COUNTRY_KEYS), _find(d, LANG_KEYS)
            if country: ko, basis = (country in KR or country.upper() in ("KR", "KOR")), "country"
            elif lang: ko, basis = lang.lower().startswith("ko"), "lang"
            else: ko, basis = bool(HANGUL.search(txt)), "hangul"
            if all_ko: ko, basis = True, "platform"
            out[json.dumps(d, sort_keys=True, default=str)] = (ko, round(s, 2), basis, body[:600])
    return list(out.items())

def _advance(page):
    # Never use broad "다음"/"Next" labels: they can match date-picker navigation.
    controls = (
        page.get_by_role(
            "button",
            name=re.compile(
                r"^(?:next page|more reviews|see more reviews|show more reviews|load more reviews|"
                r"후기 더보기|리뷰 더보기|다음 페이지|クチコミをもっと見る|"
                r"口コミをもっと見る|次のページ|次ページ)$",
                re.I,
            ),
        ),
        page.locator('button[aria-label="Next page"]'),
        page.locator('[data-testid*="pagination"] button[aria-label="Next"]'),
    )
    for locator in controls:
        try:
            if locator.count() and locator.first.is_visible() and locator.first.is_enabled():
                locator.first.click(timeout=2500)
                return True
        except Exception:
            pass
    return False


REVIEW_CONTROL_RE = re.compile(
    r"^(?:see|read|view|show) all [\d, ]*reviews?$|"
    r"^(?:guest )?reviews?(?: \([\d,]+\))?$|"
    r"^(?:후기|리뷰)(?: 전체| 모두보기| 더보기)?$|"
    r"^(?:クチコミ|口コミ|レビュー)(?:\s*[（(]?[\d,]+[）)]?)?$",
    re.I,
)


def _open_review_control(page) -> str | None:
    """Click only an explicit review tab/button/link, never arbitrary page text."""
    controls = (
        ("testid", page.locator('[data-testid="fr-read-all-reviews"]')),
        ("tab", page.get_by_role("tab", name=REVIEW_CONTROL_RE)),
        ("button", page.get_by_role("button", name=REVIEW_CONTROL_RE)),
        ("link", page.get_by_role("link", name=REVIEW_CONTROL_RE)),
    )
    for kind, locator in controls:
        try:
            if locator.count() and locator.first.is_visible() and locator.first.is_enabled():
                locator.first.click(timeout=2500)
                return kind
        except Exception:
            continue
    return None

PAGE_KEYS = ("pageIndex", "pageNo", "pageNumber", "page", "currentPage", "pageNum")
OFFSET_KEYS = ("offset", "start", "skip", "startingIndex", "startIndex")
SIZE_KEYS = ("limit", "size", "pageSize", "first", "count")

def _pager(o, path=()):
    """요청 본문(JSON)에서 페이지 번호/오프셋 키를 재귀로 찾는다 → (경로, 한 번에 올릴 값, 현재값)"""
    isint = lambda v: isinstance(v, int) and not isinstance(v, bool)
    if isinstance(o, dict):
        for ok in OFFSET_KEYS:
            if isint(o.get(ok)):
                sz = next((o[k] for k in SIZE_KEYS if isint(o.get(k)) and o[k] > 0), None)
                if sz: return list(path) + [ok], sz, o[ok]
        for pk in PAGE_KEYS:
            if isint(o.get(pk)): return list(path) + [pk], 1, o[pk]
        for k, v in o.items():
            r = _pager(v, path + (k,))
            if r: return r
    elif isinstance(o, list):
        for i, v in enumerate(o):
            r = _pager(v, path + (i,))
            if r: return r
    return None

def _set_path(o, path, val):
    o = json.loads(json.dumps(o)); cur = o
    for k in path[:-1]: cur = cur[k]
    cur[path[-1]] = val
    return o

def _diag(tag, scale, allcap):
    """리뷰를 못 찾았을 때: 어떤 JSON이 오갔는지 요약해서 보여준다 (이 줄들을 그대로 복사해 보내면 원인 파악이 빠르다)"""
    stats = []
    for c in allcap:
        ds = [d for d in _walk(c[1]) if _score10(d, scale) is not None]
        txt = [d for d in ds if any(isinstance(d.get(k), str) and len(d[k]) >= 8 for k in TEXT_KEYS if k not in ("title", "reviewTitle"))]
        stats.append((len(txt), len(ds), c[2] if len(c) > 2 else "", c[0][:100]))
    print(f"  (진단:{tag}) 받은 JSON {len(allcap)}개, 리뷰 후보 {sum(s[0] for s in stats)}개")
    for s in sorted(stats, reverse=True)[:4]: print(f"  (진단:{tag}) 리뷰형 {s[0]} / 점수형 {s[1]} / {s[2]} {s[3]}")

def sample_reviews(
    page,
    url,
    scale=10,
    limit=300,
    tag="",
    all_ko=False,
    trigger=None,
    reuse_current_page=False,
    initial_status=None,
):
    captured, allcap, seen, rows = [], [], set(), []
    review_control = None
    pagination_clicks = 0
    scroll_steps = 0
    response_status = None
    idle = 0
    rf = lambda cap: _reviews_from(cap, scale, all_ko)

    def on_resp(response):
        try:
            if "json" in (response.headers.get("content-type") or "") and any(
                key in response.url.lower()
                for key in ("review", "comment", "graphql", "rating")
            ):
                captured.append((
                    response.url,
                    response.json(),
                    response.request.method,
                    response.request.post_data,
                ))
        except Exception:
            pass

    page.on("response", on_resp)
    try:
        current_url = (getattr(page, "url", "") or "").split("#")[0]
        target_url = url.split("#")[0]
        if reuse_current_page and current_url == target_url:
            response_status = initial_status
        else:
            navigation = page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
            response_status = navigation.status if navigation else None
        pause(page, 2500, 3500)
        try:
            page.locator("#onetrust-accept-btn-handler").click(timeout=2000)
        except Exception:
            pass

        # The legacy trigger argument is intentionally ignored. Arbitrary text
        # matching "reviews" could activate a nearby unrelated control.
        review_control = _open_review_control(page)
        if review_control:
            pause(page, 1200, 2200)

        for _ in range(limit // 4 + 12):
            new = [(key, value) for key, value in rf(captured) if key not in seen]
            allcap += captured
            captured.clear()
            seen.update(key for key, _ in new)
            rows += [value for _, value in new]
            idle = 0 if new else idle + 1
            if len(rows) >= limit or idle >= 4:
                break
            if not _advance(page):
                page.mouse.wheel(0, 2500)
                scroll_steps += 1
            else:
                pagination_clicks += 1
            pause(page, 1000, 1800)

        if len(rows) < limit:   # Replay only the observed review POST with its pagination field advanced.
            src = next((
                item for item in allcap
                if len(item) > 3 and item[2] == "POST" and item[3] and rf([item])
            ), None)
            try:
                body = json.loads(src[3]) if src else None
            except Exception:
                body = None
            pager = _pager(body) if body is not None else None
            for index in (range(1, 60) if pager else []):
                if len(rows) >= limit:
                    break
                data = page.evaluate(
                    "async ([u, b]) => { const r = await fetch(u, {method: 'POST', headers: {'content-type': 'application/json'}, body: JSON.stringify(b), credentials: 'include'}); return r.ok ? await r.json() : null; }",
                    [src[0], _set_path(body, pager[0], pager[2] + index * pager[1])],
                )
                new = [(key, value) for key, value in rf([(src[0], data)]) if key not in seen] if data else []
                if not new:
                    break
                seen.update(key for key, _ in new)
                rows += [value for _, value in new]
                pause(page, 600, 1200)
    finally:
        try:
            page.remove_listener("response", on_resp)
        except Exception:
            pass

    if scale == 0 and rows and max(row[1] for row in rows) <= 5:
        rows = [(is_ko, round(score * 2, 2), basis, text) for is_ko, score, basis, text in rows]
    ko = [row for row in rows if row[0]]
    by = {}
    for row in rows:
        by[row[2]] = by.get(row[2], 0) + 1
    avg = lambda values: round(sum(values) / len(values), 2) if values else None

    score_objects = 0
    body_objects = 0
    for captured_item in allcap:
        for obj in _walk(captured_item[1]):
            if _score10(obj, scale) is not None:
                score_objects += 1
                if len(_body(obj)) >= 8:
                    body_objects += 1

    diagnostics = {
        "page_accessible": response_status is None or 200 <= response_status < 400,
        "http_status": response_status,
        "final_url": page.url,
        "page_title": (page.title() or "")[:180],
        "review_control_clicked": review_control,
        "json_responses": len(allcap),
        "review_objects_with_score": score_objects,
        "review_objects_with_body": body_objects,
        "parsed_review_rows": len(rows),
        "pagination_clicks": pagination_clicks,
        "scroll_steps": scroll_steps,
        "idle_rounds": idle,
    }
    if len(rows) < MIN_SAMPLE and tag and DEBUG_DIR:
        _diag(tag, scale, allcap)
        (DEBUG_DIR / f"{tag}_responses.json").write_text(
            json.dumps([[item[0], str(item[1])[:2000]] for item in allcap[:40]], ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
    return {
        "n": len(rows),
        "n_ko": len(ko),
        "all_mean": avg([row[1] for row in rows]),
        "ko_mean": avg([row[1] for row in ko]),
        "basis": max(by, key=by.get) if by else "",
        "texts": [(row[0], row[1], row[3]) for row in rows[:400]],
        "diagnostics": diagnostics,
    }

def merge_sample(base, s):
    base.texts = s.get("texts", [])
    base.diagnostics = s.get("diagnostics", {})
    if s["n"] < MIN_SAMPLE:
        base.note += f" | 리뷰 표본 {s['n']}건으로 부족해 한국인 분리 불가"; return base
    base.sample_all, base.sample_n, base.count_kr, base.kr_basis = s["all_mean"], s["n"], s["n_ko"], s["basis"]
    if s["n_ko"] >= MIN_KR:
        base.rating_kr = s["ko_mean"]
    if base.rating_all is None: base.rating_all, base.count_all = s["all_mean"], s["n"]
    base.note += f" | 표본 {s['n']}건 중 한국인 {s['n_ko']}건({s['basis']} 기준)" + ("" if s["n_ko"] >= MIN_KR else ", 표본 부족으로 평점 제외")
    return base

def fetch_sampled(key, scale=10):
    gen = fetch_generic(key, scale, collect_reviews=False)
    def run(page, url, limit=300): return merge_sample(gen(page, url), sample_reviews(page, url, scale, limit, key))
    return run

def sample_expedia(page, url, rating, count, limit=300, initial_status=None):
    base = Result("expedia", url, rating_all=rating, count_all=count or 0, note="공식 평점")
    sample = sample_reviews(
        page,
        url,
        10,
        limit,
        "expedia",
        reuse_current_page=True,
        initial_status=initial_status,
    )
    return merge_sample(base, sample)

def fetch_yanolja(page, url, limit=0):
    base = _yanolja_rating(page, url)
    s = sample_reviews(page, url, 0, limit or 200, "yanolja", all_ko=True)
    base.texts = s["texts"]; base.diagnostics = s.get("diagnostics", {}); base.note += f" | 후기 텍스트 {len(s['texts'])}건"
    return base

def fetch_rakuten(page, url, limit=0):
    """라쿠텐 트래블 한국어 페이지(5점 만점). 두 가지 배치를 처리:
    A) '투숙객 평점 및 이용 후기 4.3 ... 작성한 이용 후기 405'   B) '투숙객 평점 ... 이용 후기 149 4.2'"""
    url = re.sub(r"(travel\.rakuten\.com)/[a-z]{2,3}/[a-z]{2}-[a-z]{2}/", r"\1/kor/ko-kr/", url)   # 영어 페이지는 문구가 달라 한국어 페이지로 고정
    page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(3500); t = page.inner_text("body")
    b = re.search(r"이용 후기\s*([\d,]+)\s*(\d\.\d)", t)
    a = re.search(r"투숙객 평점 및 이용 후기\s*(\d\.\d)", t) or re.search(r"Guest ratings? (?:and|&) reviews?\s*(\d\.\d)", t, re.I)
    c = re.search(r"작성한 이용 후기\s*([\d,]+)", t) or re.search(r"이용 후기 총\s*([\d,]+)\s*건", t) or re.search(r"([\d,]+)\s*reviews", t, re.I)
    if b: rating, count = float(b.group(2)), int(b.group(1).replace(",", ""))
    elif a: rating, count = float(a.group(1)), (int(c.group(1).replace(",", "")) if c else 0)
    else: return Result("rakuten", url, note="평점 문구 못 찾음: --debug HTML 확인")
    base = Result("rakuten", url, rating_all=round(rating / 5 * 10, 2), count_all=count, note="5점 만점 환산")
    return merge_sample(base, sample_reviews(page, url, 5, limit or 200, "rakuten"))

def fetch_ikyu(page, url, limit=300):
    """잇큐 해외호텔. 일본어/한국어 페이지에서 평점과 후기 표본을 읽는다."""
    url = re.sub(r"(ikyu\.com/ko-kr/\d+)/?.*", r"\1/review/", url)
    page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(3500)
    body = page.inner_text("body")
    m = (
        re.search(r"종합 점수\s*(\d\.\d+)\s*\(([\d,]+)\)", body)
        or re.search(r"(\d\.\d)\s*(?:すばらしい|非常に良い|良い)?\s*[（(]([\d,]+)件[）)]", body)
        or re.search(r"([\d,]+)件のクチコミ[\s\S]{0,80}?(\d\.\d)", body)
    )
    if not m:
        return Result("ikyu", url, note="평점/리뷰 수를 찾지 못함: --debug HTML 확인")
    if "件のクチコミ" in m.group(0):
        count, rating = int(m.group(1).replace(",", "")), float(m.group(2))
    else:
        rating, count = float(m.group(1)), int(m.group(2).replace(",", ""))
    base = Result("ikyu", url, rating_all=round(rating / 5 * 10, 2), count_all=count, note="5점 만점 환산")
    return merge_sample(base, sample_reviews(page, url, 5, limit or 300, "ikyu"))

def google_reviews(page, place_url, limit=300):
    """Open the Google Maps review panel and read original Korean review text."""
    target_url = (
        re.sub(r"hl=\w+", "hl=ko", place_url)
        if "hl=" in place_url
        else place_url + ("&" if "?" in place_url else "?") + "hl=ko"
    )
    page.goto(target_url, wait_until="domcontentloaded")
    page.wait_for_timeout(4500)

    tab_name = re.compile(r"^(?:리뷰|Reviews)(?:\s*[\d,]+)?$", re.I)
    tab_clicked = None
    tab_candidates = 0
    for role in ("tab", "button"):
        try:
            locator = page.get_by_role(role, name=tab_name)
            tab_candidates += locator.count()
            if locator.count() and locator.first.is_visible() and locator.first.is_enabled():
                locator.first.click(timeout=4000)
                tab_clicked = role
                break
        except Exception:
            continue
    page.wait_for_timeout(1800)

    card_selector = '[data-review-id], .jftiEf'
    cnt = "() => document.querySelectorAll('[data-review-id], .jftiEf').length"
    pos = "() => { const r = document.querySelector('[data-review-id], .jftiEf'); if (!r) return null; const b = r.getBoundingClientRect(); return {x: b.x + b.width / 2, y: b.y + Math.min(b.height / 2, 60)}; }"
    box = ("() => { const r = document.querySelector('[data-review-id], .jftiEf'); if (!r) return 0; let e = r.parentElement;"
           " while (e && !(e.scrollHeight > e.clientHeight + 20 && getComputedStyle(e).overflowY !== 'visible')) e = e.parentElement; if (e) e.scrollTop = e.scrollHeight; return 1; }")
    expand = "() => document.querySelectorAll('[data-review-id] button.w8nwRe, .jftiEf button.w8nwRe, [data-review-id] button[aria-label*=\\\"더보기\\\"], .jftiEf button[aria-label*=\\\"더보기\\\"], [data-review-id] button[aria-label*=\\\"More\\\"], .jftiEf button[aria-label*=\\\"More\\\"]').forEach(b => { try { b.click(); } catch (e) {} })"
    grab = ("() => Array.from(document.querySelectorAll('[data-review-id], .jftiEf')).map(el => { const t = el.querySelector('.wiI7pd, .MyEned'); const s = el.querySelector('[aria-label*=\\\"별\\\"], [aria-label*=\\\"star\\\"], .kvMYJc');"
            " return {id: el.getAttribute('data-review-id') || el.getAttribute('data-reviewid') || el.getAttribute('aria-label') || el.innerText.slice(0, 160), text: t ? t.innerText : '', stars: s ? (s.getAttribute('aria-label') || '') : '', raw: el.innerText.slice(0, 1200)}; })")
    last, same = 0, 0
    for i in range(160):
        p = page.evaluate(pos)
        if p:
            page.mouse.move(p["x"], p["y"])
        page.mouse.wheel(0, 4000)
        page.evaluate(box)
        if i % 3 == 0:
            page.evaluate(expand)
        pause(page, 700, 1300)
        n = page.evaluate(cnt)
        same = same + 1 if n == last else 0
        last = n
        if same >= 6 or n >= limit * 2:
            break
    page.evaluate(expand)
    page.wait_for_timeout(500)

    seen, texts = set(), []
    for review in page.evaluate(grab):
        if review["id"] in seen:
            continue
        seen.add(review["id"])
        body = (review["text"] or "").strip()
        if not body:
            continue
        match = re.search(r"(\d)", review["stars"])
        korean_original = (
            bool(HANGUL.search(body))
            and not re.search(r"번역|Translated|원문 보기|See original", review["raw"])
        )
        texts.append((korean_original, float(match.group(1)) * 2 if match else None, body[:600]))

    probe = page.evaluate(
        """() => ({
            reviewCards: document.querySelectorAll('[data-review-id], .jftiEf').length,
            legacyCards: document.querySelectorAll('[data-review-id]').length,
            classCards: document.querySelectorAll('.jftiEf').length,
            articleNodes: document.querySelectorAll('[role="article"]').length,
            reviewTabs: Array.from(document.querySelectorAll('[role="tab"], button'))
                .map(el => (el.innerText || el.getAttribute('aria-label') || '').trim())
                .filter(label => /리뷰|reviews?/i.test(label)).slice(0, 12)
        })"""
    )
    return texts[:limit * 2], len(seen), {
        "review_tab_clicked": tab_clicked,
        "review_tab_candidates": tab_candidates,
        "dom_probe": probe,
    }

def fetch_google(page, name, city=None, limit=300):
    """Search Google Maps with every English/Korean alias and read the matched place's reviews."""
    names = list(name) if isinstance(name, (list, tuple)) else [str(name)]
    chosen_name = ""
    navigation = None
    for variant in names:
        query = " ".join(part for part in (str(variant).strip(), str(city or "").strip()) if part)
        navigation = page.goto(
            "https://www.google.com/maps/search/" + up.quote(query) + "?hl=en",
            wait_until="domcontentloaded",
        )
        page.wait_for_timeout(3500)
        h1 = page.query_selector("h1")
        candidate_head = (
            (page.title() or "") + " "
            + (h1.inner_text() if h1 else "") + " "
            + page.inner_text("body")[:5000]
        )
        threshold = 0.60 if HANGUL.search(variant) else 0.80
        if coverage(variant, candidate_head) >= threshold:
            chosen_name = variant
            break

    if not chosen_name:
        return Result(
            "google",
            page.url,
            note="검색 페이지는 열렸지만 영문/한국어 숙소명과 일치하는 장소를 확인하지 못함",
            diagnostics={
                "page_accessible": bool(navigation and 200 <= navigation.status < 400),
                "http_status": navigation.status if navigation else None,
                "final_url": page.url,
                "name_variants_checked": names,
                "stage": "place_match_failed",
            },
        )

    html = page.content()
    rating = re.search(r'aria-label="(\d\.\d) stars?\s*"', html)
    count = re.search(r"([\d,]+)\s+reviews", page.inner_text("body"), re.I)
    if not rating:
        return Result(
            "google",
            page.url,
            note="장소 페이지 일치 확인, 평점 DOM 추출 실패",
            diagnostics={
                "page_accessible": True,
                "http_status": navigation.status if navigation else None,
                "final_url": page.url,
                "matched_name_variant": chosen_name,
                "stage": "place_matched_rating_not_parsed",
            },
        )

    result = Result(
        "google",
        page.url,
        rating_all=round(float(rating.group(1)) / 5 * 10, 2),
        count_all=int(count.group(1).replace(",", "")) if count else 0,
        note="5점 만점 환산",
    )
    try:
        result.texts, loaded, dom_diagnostics = google_reviews(page, page.url, limit)
        result.note += (
            f" | 리뷰 {loaded}개 불러와 "
            f"한국어 원문 {sum(1 for item in result.texts if item[0])}개"
        )
        result.diagnostics = {
            "page_accessible": True,
            "http_status": navigation.status if navigation else None,
            "final_url": page.url,
            "matched_name_variant": chosen_name,
            "review_dom_cards": loaded,
            "parsed_review_rows": len(result.texts),
            **dom_diagnostics,
            "stage": "review_dom_extraction",
        }
        if loaded == 0 and DEBUG_DIR:
            (DEBUG_DIR / "google_reviews.html").write_text(page.content(), encoding="utf-8")
    except Exception as exc:
        result.note += f" | 구글 리뷰 읽기 실패: {str(exc)[:60]}"
        result.diagnostics = {
            "page_accessible": True,
            "http_status": navigation.status if navigation else None,
            "final_url": page.url,
            "matched_name_variant": chosen_name,
            "stage": "review_extraction_error",
            "error": f"{type(exc).__name__}: {str(exc)[:160]}",
        }
    return result

# 실험적(*): 사이트 구조 미검증. 실패하면 --debug HTML을 보고 이 표만 고치면 된다. 한국어 호텔명을 얻기 위해 yeogi를 맨 앞에 둔다.
PLATFORMS = {
    "yeogi":       {"site": "yeogi.com/overseas-accommodations", "pat": r"yeogi\.com/overseas-accommodations/\d+", "fetch": fetch_yeogi},
    "booking":     {"site": "booking.com/hotel", "pat": r"booking\.com/hotel/[a-z]{2}/[^/?]+\.html", "fetch": fetch_booking},
    "trip":        {"site": "trip.com/hotels", "pat": r"trip\.com/hotels/.*detail", "fetch": fetch_sampled("trip", 10)},
    "yanolja":     {"site": "nol.yanolja.com/stay/overseas", "pat": r"nol\.yanolja\.com/stay/overseas/[\w-]+", "fetch": fetch_yanolja},
    "agoda":       {"site": "agoda.com", "pat": r"agoda\.com/[\w-]+/hotel/[\w-]+\.html", "fetch": fetch_agoda},               # *
    "tripadvisor": {"site": "tripadvisor.com", "pat": r"tripadvisor\.[\w.]+/Hotel_Review-[\w-]+\.html", "fetch": fetch_sampled("tripadvisor", 5)},  # *
    "klook":       {"site": "klook.com", "pat": r"klook\.com/[\w-]*/?hotels?/(?:detail|hotel)/[\w-]+", "fetch": fetch_sampled("klook", 5)},        # *
    "rakuten":     {"site": "travel.rakuten.com", "pat": r"travel\.rakuten\.com/.*hotel", "fetch": fetch_rakuten},                                # *
    "myrealtrip":  {"site": "myrealtrip.com", "pat": r"myrealtrip\.com/.*(?:accommodation|stay|hotel)", "fetch": fetch_generic("myrealtrip", 5, korean=True)},  # *
    "triple":      {"site": "triple.guide", "pat": r"triple\.guide/pois/[\w-]+", "fetch": fetch_generic("triple", 5, korean=True)},                   # * 한국 여행 앱
    "hotelpass":   {"site": "hotelpass.com", "pat": r"hotelpass\.com/.*hotel", "fetch": fetch_generic("hotelpass", 10, korean=True)},            # * 한국 해외호텔 예약
    "interpark":   {"site": "tour.interpark.com", "pat": r"tour\.interpark\.com/.*hotel", "fetch": fetch_generic("interpark", 10, korean=True)},   # * 인터파크 투어
    "ikyu":        {"site": "kaigai.ikyu.com", "pat": r"(?:kaigai\.)?ikyu\.com/(?:ko-kr/)?\d+", "fetch": fetch_ikyu},                              # *
    "accor":       {"site": "all.accor.com", "pat": r"all\.accor\.com/hotel/[A-Z0-9]+", "fetch": fetch_sampled("accor", 5)},
    "jalan":       {"site": "jalan.net", "pat": r"jalan\.net/yad\d+", "fetch": fetch_generic("jalan", 5)},                                       # *
    "google":      {"direct": fetch_google, "domain": "google.com"},                                                                                                      # *
}

# 기본 실행은 판매·리뷰 상세 페이지가 공개 확인된 해외 플랫폼 중심으로 한다.
# 국내 OTA 및 추가 후보는 all/kr 탐색 프리셋에서 별도 확인한다.
DEFAULT_PLATFORMS = ["expedia", "accor", "booking", "trip", "agoda", "tripadvisor", "klook", "ikyu", "google"]
PRESETS = {"all": ["expedia"] + list(PLATFORMS), "kr": ["yeogi", "yanolja", "triple", "hotelpass", "interpark", "myrealtrip"], "default": DEFAULT_PLATFORMS}
