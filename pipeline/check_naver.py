"""네이버 검색 키 확인:  uv run python check_naver.py   (NAVER_API=hub 기본 / legacy)"""
import json, os, urllib.error, urllib.request
from dotenv import load_dotenv
from naver import request_url
from net import ctx

load_dotenv()
cid, sec, mode = (os.getenv("NAVER_CLIENT_ID") or "").strip(), (os.getenv("NAVER_CLIENT_SECRET") or "").strip(), os.getenv("NAVER_API", "hub")
if not (cid and sec):
    print("pipeline/.env에 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET이 없습니다. README의 'NAVER API HUB 키 받기'를 따라 발급해서 넣으세요."); raise SystemExit(1)
url, headers = request_url("blog", "오사카 호텔 후기", 1, mode, cid, sec); url = url.replace("display=100", "display=3")
try:
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15, context=ctx()))
    print(f"성공({mode})! 블로그 검색 결과 총 {d.get('total', 0):,}건, 첫 글: {(d.get('items') or [{}])[0].get('title', '-')}")
except urllib.error.HTTPError as e:
    hint = {401: "키가 틀렸거나 종류가 다릅니다. 신규 키는 NAVER API HUB(NCP 콘솔)에서 받은 값이어야 하고, 개발자센터 키는 NAVER_API=legacy일 때만 씁니다.",
            403: "이 키에 검색 API 사용 권한이 없습니다. NCP 콘솔의 NAVER API HUB에서 검색 API 이용 신청/상품 연결을 확인하세요.",
            429: "호출 한도를 넘었습니다."}.get(e.code, "")
    print(f"실패(HTTP {e.code}, mode={mode}): {e.read().decode('utf-8', 'ignore')[:200]}\n  → {hint}")
except Exception as e: print("실패:", e)
