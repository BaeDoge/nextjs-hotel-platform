"""네이버 검색 API 키가 제대로 들어갔는지 확인한다.   uv run python check_naver.py"""
import json, os, urllib.error, urllib.parse, urllib.request
from dotenv import load_dotenv
from net import ctx

load_dotenv()
cid, sec = (os.getenv("NAVER_CLIENT_ID") or "").strip(), (os.getenv("NAVER_CLIENT_SECRET") or "").strip()
if not (cid and sec):
    print("pipeline/.env에 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET이 없습니다. README의 '네이버 API 키 받기'를 따라 발급해서 넣으세요."); raise SystemExit(1)
url = "https://openapi.naver.com/v1/search/blog.json?query=" + urllib.parse.quote("오사카 호텔 후기") + "&display=3"
try:
    d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec}), timeout=15, context=ctx()))
    print(f"성공! 블로그 검색 결과 총 {d['total']:,}건, 첫 글 제목: {d['items'][0]['title'] if d['items'] else '-'}")
except urllib.error.HTTPError as e:
    hint = {401: "Client ID/Secret이 틀렸거나 앞뒤에 공백/따옴표가 섞였습니다. 값을 다시 복사하세요.",
            403: "이 애플리케이션에 '검색' API 사용 권한이 없습니다. 내 애플리케이션 > API 설정에서 '검색'을 체크하세요.",
            429: "하루 호출 한도(25,000회)를 넘었습니다. 내일 다시 시도하세요."}.get(e.code, "")
    print(f"실패(HTTP {e.code}): {e.read().decode('utf-8', 'ignore')[:200]}\n  → {hint}")
except Exception as e: print("실패:", e)
