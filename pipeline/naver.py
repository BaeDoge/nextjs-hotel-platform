"""네이버 검색(블로그·카페)에서 한국인이 쓴 후기 문장을 모은다. 키가 없으면 건너뛴다.
※ 개발자센터(developers.naver.com) 신규 키 발급이 막혀, 신규 키는 NAVER API HUB(네이버 클라우드 플랫폼)에서 받는다. README 참고.
  NAVER_API=hub(기본) → X-NCP-APIGW-API-KEY-ID / X-NCP-APIGW-API-KEY     NAVER_API=legacy → 예전 개발자센터 키(X-Naver-Client-Id/Secret)"""
import html, json, math, os, re, urllib.parse, urllib.request
from net import ctx

GENERIC = {"호텔", "오사카", "도쿄", "교토", "후쿠오카", "나고야", "삿포로", "오키나와", "우메다", "난바", "신사이바시", "도톤보리", "리조트", "앤", "&", "by"}
AD = re.compile(r"원고료|협찬|체험단|제공받|소정의|광고")
HUB = "https://naverapihub.apigw.ntruss.com/search/v1"

def core_tokens(name_ko):
    toks = [t for t in re.findall(r"[가-힣A-Za-z0-9]+", name_ko or "") if len(t) >= 2]
    return [t for t in toks if t not in GENERIC] or toks

def strip_tags(s): return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

def request_url(kind, q, start, mode, cid, sec):
    if mode == "legacy":
        return f"https://openapi.naver.com/v1/search/{kind}.json?query={urllib.parse.quote(q)}&display=100&start={start}&sort=sim", {"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec}
    return f"{HUB}/{kind}?query={urllib.parse.quote(q)}&display=100&start={start}&sort=sim&format=json", {"X-NCP-APIGW-API-KEY-ID": cid, "X-NCP-APIGW-API-KEY": sec}

def naver_reviews(name_ko, limit=300):
    cid, sec, mode = (os.getenv("NAVER_CLIENT_ID") or "").strip(), (os.getenv("NAVER_CLIENT_SECRET") or "").strip(), os.getenv("NAVER_API", "hub")
    if not (cid and sec):
        print("  (네이버) NAVER_CLIENT_ID/SECRET이 없어 건너뜁니다. README의 'NAVER API HUB 키 받기' 참고"); return []
    toks = core_tokens(name_ko); need = max(1, math.ceil(len(toks) / 2)); out, seen = [], set()
    for q in (f"{name_ko} 후기", f"{name_ko} 숙박 리뷰"):
        for kind in ("blog", "cafearticle"):
            for start in range(1, min(limit, 300) + 1, 100):
                url, headers = request_url(kind, q, start, mode, cid, sec)
                try: items = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20, context=ctx())).get("items", [])
                except Exception as e: print("  (네이버) 호출 실패:", str(e)[:80]); items = []
                for it in items:
                    link, text = it.get("link"), f"{strip_tags(it.get('title'))}. {strip_tags(it.get('description'))}"
                    if link in seen or AD.search(text) or sum(t in text for t in toks) < need: continue
                    seen.add(link); out.append({"source": "naver", "score10": None, "text": text, "ko": True})
                if len(items) < 100: break
    return out[:limit]
