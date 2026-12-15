"""이미 올라간 숙소(data/hotels/*.json)의 정보를 다시 수집해 갱신한다. 오래된 숙소부터 처리한다.
  uv run python refresh.py --older-than 14 --max-hotels 20 --dry-run
  uv run python refresh.py --older-than 30 --deep                 # 후기를 더 많이 모아 갱신"""
import argparse, datetime as dt, json, pathlib, random, time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
import collect

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--older-than", type=float, default=14, help="이 일수보다 오래된 숙소만 갱신")
    ap.add_argument("--max-hotels", type=int, default=20); ap.add_argument("--sleep", type=float, default=20)
    ap.add_argument("--slug", help="특정 숙소 하나만 (slug)")
    collect.add_common(ap)
    a = ap.parse_args(); load_dotenv()
    today, rows = dt.date.today(), []
    for f in sorted((pathlib.Path("..") / "data" / "hotels").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if a.slug and d.get("slug") != a.slug: continue
        try: age = (today - dt.date.fromisoformat(d.get("updated_at") or "2000-01-01")).days
        except ValueError: age = 9999
        if age >= a.older_than and d.get("affiliate_url"): rows.append((age, d))
    rows.sort(key=lambda x: -x[0]); rows = rows[:a.max_hotels]
    print(f"갱신 대상 {len(rows)}곳 (기준: {a.older_than:g}일 이상 지난 숙소)")
    deployed_slugs = set()
    with sync_playwright() as p:
        ctx = collect.open_ctx(p, a.headless)
        for i, (age, d) in enumerate(rows, 1):
            print(f"\n=== [{i}/{len(rows)}] {d.get('name_ko') or d['slug']} (마지막 갱신 {age}일 전) ===")
            page = ctx.new_page()
            try:
                result = collect.collect_one(page, d["affiliate_url"], a, affiliate_url=d["affiliate_url"])
                if result and (result.get("info") or {}).get("slug"):
                    deployed_slugs.add(result["info"]["slug"])
            except Exception as e: print("오류:", e)
            finally: page.close()
            time.sleep(random.uniform(a.sleep * 0.5, a.sleep * 1.5))
        ctx.close()
    if deployed_slugs and not a.dry_run and not a.no_site_data:
        from git_deploy import deploy_generated
        deploy_generated(deployed_slugs)

if __name__ == "__main__": main()
