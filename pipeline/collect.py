"""호텔 1개 수집. 입력은 Expedia 제휴 링크 하나뿐.
  uv run python collect.py --expedia-url https://expedia.com/affiliates/xxx --dry-run
흐름: Expedia에서 호텔명/좌표/이미지 파싱 → 호텔명으로 각 플랫폼 후보 검색 → 이름 일치(100%)만 자동 채택 → 수집 → 통계 → JSON 저장(+Supabase)"""
import argparse, json, os, pathlib
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from sources import PLATFORMS, candidates, korean_name, resolve_expedia

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expedia-url", required=True)
    ap.add_argument("--platforms", default=",".join(PLATFORMS))
    ap.add_argument("--limit", type=int, default=300, help="Booking 리뷰 표본 수")
    ap.add_argument("--headed", action="store_true"); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--debug", action="store_true", help="실패 시 HTML/스크린샷을 out/debug에 저장")
    a = ap.parse_args(); load_dotenv()
    out = pathlib.Path("out"); (out / "debug").mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(".browser-profile", headless=not a.headed, locale="en-US")
        page = ctx.new_page()
        info = resolve_expedia(page, a.expedia_url); print("Expedia:", {k: v for k, v in info.items() if k != "images"}, f"이미지 {len(info['images'])}장")
        ko = korean_name(info["name"]); variants = [info["name"]] + ([ko] if ko else [])
        results, queue = [], {}
        if info["rating"]: results.append({"platform": "expedia", "url": a.expedia_url, "rating_all": info["rating"], "count_all": info["review_count"] or 0, "rating_kr": None, "count_kr": 0, "nations": [], "note": "공식 평점"})
        for key in a.platforms.split(","):
            try:
                cands = candidates(page, key, variants)
                if not cands or cands[0]["score"] < 1.0:
                    queue[key] = cands[:3]; print(f"[{key}] 자동 매칭 실패 → review_queue에 후보 저장"); continue
                r = PLATFORMS[key]["fetch"](page, cands[0]["url"], a.limit); results.append(r.__dict__)
                print(f"[{key}] {cands[0]['title'][:50]} | 전체 {r.rating_all}({r.count_all}) 한국인 {r.rating_kr}({r.count_kr}) | {r.note}")
            except Exception as e:
                print(f"[{key}] 오류: {e}")
                if a.debug: page.screenshot(path=str(out / "debug" / f"{key}.png")); (out / "debug" / f"{key}.html").write_text(page.content(), encoding="utf-8")
        ctx.close()
    (out / f"{info['slug']}.json").write_text(json.dumps({"info": info, "results": results, "review_queue": queue, "name_ko": ko}, ensure_ascii=False, indent=2), encoding="utf-8")
    if not a.dry_run: upload(a.expedia_url, info, ko, results)

def upload(url, info, ko, results):
    from supabase import create_client
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    b = next((r for r in results if r["platform"] == "booking"), None)
    ok = bool(b and b["count_all"] >= 100 and b["count_kr"] >= 20)             # 품질 게이트
    h = sb.table("hotels").upsert({"slug": info["slug"], "name_ko": ko or info["name"], "name_en": info["name"], "area": "오사카", "affiliate_url": url,
        "images": info["images"][:8], "hero_image": info["images"][0] if info["images"] else None, "published": ok}, on_conflict="slug").execute().data[0]
    for r in results:
        sb.table("platform_ratings").upsert({"hotel_id": h["id"], "platform": r["platform"], "rating_all": r["rating_all"], "count_all": r["count_all"],
            "rating_kr": r["rating_kr"], "count_kr": r["count_kr"]}).execute()
    for n in (b["nations"] if b else []): sb.table("nationality_stats").upsert({"hotel_id": h["id"], **n}).execute()
    print("업로드 완료, published =", ok)

if __name__ == "__main__": main()
