"""호텔 1개 수집 → Stay-at 사이트 페이지 생성. 입력은 Expedia 제휴 링크 하나.
  uv run python collect.py --expedia-url <링크> --dry-run            # 수집만, out/*.json 저장
  uv run python collect.py --expedia-url <링크> --publish            # 수집 + Supabase 업로드 + 사이트 페이지 갱신
흐름: Expedia(호텔명/이미지) → 각 플랫폼 후보 검색·검증 → 평점 수집 → 소개 문장 생성 → 업로드 → 사이트 재생성(ISR)"""
import argparse, json, os, pathlib, re, urllib.parse as up, urllib.request
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
import sources
from content import make_summary
from sources import PLATFORMS, candidates, ko_from_title, korean_name, resolve_expedia, verify_candidates

HANGUL = re.compile(r"[\uac00-\ud7a3]")

def dump(page, out, tag):
    try: page.screenshot(path=str(out / "debug" / f"{tag}.png")); (out / "debug" / f"{tag}.html").write_text(page.content(), encoding="utf-8")
    except Exception as e: print("  debug 저장 실패:", e)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expedia-url", required=True)
    ap.add_argument("--platforms", default=",".join(PLATFORMS))
    ap.add_argument("--city", default="Osaka", help="구글 지도 검색용 도시명(영문)")
    ap.add_argument("--area", default="오사카", help="사이트에 표시할 지역명")
    ap.add_argument("--limit", type=int, default=300, help="Booking 리뷰 표본 수")
    ap.add_argument("--headless", action="store_true", help="기본은 브라우저 창을 띄움(Expedia는 headless를 자주 차단)")
    ap.add_argument("--dry-run", action="store_true", help="업로드하지 않고 JSON만 저장")
    ap.add_argument("--publish", action="store_true", help="품질 게이트(후기 수 기준)를 무시하고 게시 (테스트용)")
    ap.add_argument("--debug", action="store_true", help="실패 시 HTML/스크린샷을 out/debug에 저장")
    a = ap.parse_args(); load_dotenv()
    out = pathlib.Path("out"); (out / "debug").mkdir(parents=True, exist_ok=True)
    sources.DEBUG_DIR = out / "debug" if a.debug else None
    with sync_playwright() as p:
        opts = dict(headless=a.headless, locale="en-US", args=["--disable-blink-features=AutomationControlled"])
        try: ctx = p.chromium.launch_persistent_context(".browser-profile", channel="chrome", **opts)   # 설치된 Chrome 우선
        except Exception: ctx = p.chromium.launch_persistent_context(".browser-profile", **opts)
        page = ctx.new_page()
        info = resolve_expedia(page, a.expedia_url)
        print("Expedia:", {k: v for k, v in info.items() if k not in ("images", "final_url")}, f"이미지 {len(info['images'])}장")
        if a.debug and (info["blocked"] or info["error"] or not info["rating"]): dump(page, out, "expedia")
        if info["blocked"]: print("  ! Expedia가 자동 접속을 차단했습니다. 호텔명은 URL에서 얻었으니 계속 진행하지만 평점/이미지는 비어 있습니다.")
        if not info["name"]:
            print("호텔명을 얻지 못해 중단합니다. out/debug/expedia.* 를 확인하세요."); ctx.close(); return
        ko = korean_name(info["name"])
        variants = lambda: [info["name"]] + ([ko] if ko else [])      # 한국어 이름을 얻으면 이후 검색에 같이 사용
        results, queue = [], {}
        if info["rating"]: results.append({"platform": "expedia", "url": a.expedia_url, "rating_all": info["rating"], "count_all": info["review_count"] or 0, "rating_kr": None, "count_kr": 0, "nations": [], "note": "공식 평점"})
        for key in a.platforms.split(","):
            cfg = PLATFORMS[key]
            try:
                if "direct" in cfg: r, title = cfg["direct"](page, info["name"], a.city), key
                else:
                    cands = candidates(page, key, variants())
                    if not cands: print(f"[{key}] 검색 결과 0건 (검색엔진 차단 또는 쿼리 문제)"); continue
                    pick = cands[0] if cands[0]["score"] >= 1.0 else verify_candidates(page, cands, info["name"])   # 한글 제목은 페이지 본문으로 확인
                    if not pick:
                        queue[key] = cands[:3]; print(f"[{key}] 자동 매칭 실패(최고 {cands[0]['score']}): {cands[0]['title'][:60]} → review_queue에 저장"); continue
                    r, title = cfg["fetch"](page, pick["url"], a.limit), pick["title"]
                    if not ko and HANGUL.search(title): ko = ko_from_title(title)                              # 한국어 호텔명 확보
                results.append(r.__dict__)
                print(f"[{key}] {title[:40]} | 전체 {r.rating_all}({r.count_all}) 한국인 {r.rating_kr}({r.count_kr}) | {r.note}")
                if a.debug and r.rating_all is None and r.rating_kr is None: dump(page, out, key)
            except Exception as e:
                print(f"[{key}] 오류: {e}")
                if a.debug: dump(page, out, key)
        ctx.close()
    summary = make_summary(results); print("소개 문장:", summary)
    (out / f"{info['slug'] or 'hotel'}.json").write_text(json.dumps({"info": info, "results": results, "review_queue": queue, "name_ko": ko, "summary_ko": summary, "affiliate_url": a.expedia_url, "area": a.area}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장: pipeline/out/{info['slug'] or 'hotel'}.json  (웹은 저장소 루트에서 npm run dev로 로컬 미리보기)")
    if a.dry_run: print("--dry-run: Supabase 업로드는 하지 않았습니다. 사이트에 올리려면 --dry-run을 빼고 --publish로 실행하세요.")
    else: upload(a, info, ko, results, summary)

def upload(a, info, ko, results, summary):
    from supabase import create_client
    if not (os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_KEY")):
        print("SUPABASE_URL/SUPABASE_SERVICE_KEY가 pipeline/.env에 없어 업로드를 건너뜁니다. (결과는 out/*.json에 저장됨)"); return
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    pair = max((r for r in results if r["rating_all"] and r["rating_kr"] and r["count_kr"] >= 20), key=lambda r: r["count_kr"], default=None)   # 같은 플랫폼에서 전체/한국인 비교 가능한 곳
    published = a.publish or bool(pair and pair["count_all"] >= 100)   # 품질 게이트: 전체 100건·한국인 20건 이상
    nat = pair or next((r for r in results if r.get("nations")), None)
    h = sb.table("hotels").upsert({"slug": info["slug"], "name_ko": ko or info["name"], "name_en": info["name"], "area": a.area, "affiliate_url": a.expedia_url,
        "images": info["images"][:8], "hero_image": info["images"][0] if info["images"] else None, "summary_ko": summary, "published": published}, on_conflict="slug").execute().data[0]
    for r in results:
        sb.table("platform_ratings").upsert({"hotel_id": h["id"], "platform": r["platform"], "url": r["url"], "rating_all": r["rating_all"], "count_all": r["count_all"],
            "rating_kr": r["rating_kr"], "count_kr": r["count_kr"]}).execute()
    for n in (nat["nations"] if nat else []): sb.table("nationality_stats").upsert({"hotel_id": h["id"], **n}).execute()
    print("업로드 완료, published =", published)
    revalidate(info["slug"])

def revalidate(slug):
    site, secret = os.getenv("SITE_URL"), os.getenv("REVALIDATE_SECRET")
    if not (site and secret): print("SITE_URL/REVALIDATE_SECRET이 없어 즉시 갱신은 건너뜁니다(사이트는 최대 1시간 뒤 반영)."); return
    req = urllib.request.Request(f"{site.rstrip('/')}/api/revalidate?secret={up.quote(secret)}&path=/hotels/{slug}", method="POST")
    try: print("사이트 갱신:", urllib.request.urlopen(req, timeout=30).status)
    except Exception as e: print("사이트 갱신 실패:", e)
    print(f"페이지: {site.rstrip('/')}/hotels/{slug}")

if __name__ == "__main__": main()
