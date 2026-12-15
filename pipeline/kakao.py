"""다음(카카오) 검색 API로 블로그·카페 후기 문장을 모은다 (선택, 보조 출처). KAKAO_REST_API_KEY가 없으면 건너뛴다.
키 발급: https://developers.kakao.com → 내 애플리케이션 → 앱 키 → REST API 키   ※ 현재 정책/한도는 카카오 문서에서 확인하세요."""
import json, math, os, urllib.parse, urllib.request
from net import ctx
from review_text import AD, core_tokens, strip_tags

def kakao_reviews(name_ko, limit=200):
    key = (os.getenv("KAKAO_REST_API_KEY") or "").strip()
    if not key: return []
    toks = core_tokens(name_ko); need = max(1, math.ceil(len(toks) / 2)); out, seen = [], set()
    for kind in ("blog", "cafe"):
        for page in range(1, 5):
            url = f"https://dapi.kakao.com/v2/search/{kind}?query={urllib.parse.quote(name_ko + ' 후기')}&size=50&page={page}&sort=accuracy"
            try: d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": f"KakaoAK {key}"}), timeout=20, context=ctx()))
            except Exception as e: print("  (카카오) 호출 실패:", str(e)[:80]); break
            for it in d.get("documents", []):
                text = f"{strip_tags(it.get('title'))}. {strip_tags(it.get('contents'))}"
                if it.get("url") in seen or AD.search(text) or sum(t in text for t in toks) < need: continue
                seen.add(it.get("url")); out.append({"source": "kakao", "score10": None, "text": text, "ko": True})
            if d.get("meta", {}).get("is_end", True): break
    return out[:limit]
