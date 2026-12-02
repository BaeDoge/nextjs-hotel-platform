"""네이버 검색 API(공식·무료)로 한국인이 쓴 블로그/카페 후기 문장을 모은다. 키가 없으면 건너뛴다.
키 발급: https://developers.naver.com → Application 등록 → 사용 API '검색' 선택 → Client ID/Secret을 .env에 입력"""
import html, json, math, os, re, urllib.parse, urllib.request
from net import ctx

GENERIC = {"호텔", "오사카", "도쿄", "교토", "후쿠오카", "나고야", "삿포로", "오키나와", "우메다", "난바", "신사이바시", "도톤보리", "리조트", "앤", "&", "by"}
AD = re.compile(r"원고료|협찬|체험단|제공받|소정의|광고")

def core_tokens(name_ko):
    toks = [t for t in re.findall(r"[가-힣A-Za-z0-9]+", name_ko or "") if len(t) >= 2]
    core = [t for t in toks if t not in GENERIC]
    return core or toks

def _strip(s): return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

def naver_reviews(name_ko, limit=300):
    cid, sec = os.getenv("NAVER_CLIENT_ID"), os.getenv("NAVER_CLIENT_SECRET")
    if not (cid and sec):
        print("  (네이버) NAVER_CLIENT_ID/SECRET이 없어 블로그 후기 분석을 건너뜁니다. README의 '네이버 API 키 받기' 참고"); return []
    toks = core_tokens(name_ko); need = max(1, math.ceil(len(toks) / 2)); out, seen = [], set()
    for q in (f"{name_ko} 후기", f"{name_ko} 숙박 리뷰"):
        for kind in ("blog", "cafearticle"):
            for start in range(1, min(limit, 300) + 1, 100):
                url = f"https://openapi.naver.com/v1/search/{kind}.json?query={urllib.parse.quote(q)}&display=100&start={start}&sort=sim"
                try:
                    req = urllib.request.Request(url, headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec})
                    items = json.load(urllib.request.urlopen(req, timeout=20, context=ctx())).get("items", [])
                except Exception as e: print("  (네이버) 호출 실패:", str(e)[:80]); items = []
                for it in items:
                    link, text = it.get("link"), f"{_strip(it.get('title'))}. {_strip(it.get('description'))}"
                    if link in seen or AD.search(text) or sum(t in text for t in toks) < need: continue
                    seen.add(link); out.append({"source": "naver", "score10": None, "text": text})
                if len(items) < 100: break
    return out[:limit]
