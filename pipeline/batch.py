"""대량 수집: queue CSV의 숙소를 순서대로 처리한다. 이미 최근에 수집한 숙소는 건너뛰므로 끊겨도 다시 실행하면 이어서 진행된다.
  uv run python batch.py --queue queue/osaka.csv --max-hotels 10 --dry-run
  uv run python batch.py --queue queue/osaka.csv --max-hotels 200 --publish     # 업로드까지"""
import argparse, csv, datetime as dt, json, random, re, time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
import collect

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default="queue/osaka.csv")
    ap.add_argument("--max-hotels", type=int, default=10, help="이번 실행에서 처리할 숙소 수")
    ap.add_argument("--max-age-days", type=float, default=14, help="이 기간 안에 수집한 숙소는 건너뜀")
    ap.add_argument("--sleep", type=float, default=20, help="숙소 사이 평균 대기(초)")
    ap.add_argument("--force", action="store_true", help="최근 수집 여부와 상관없이 다시 수집")
    collect.add_common(ap)
    a = ap.parse_args(); load_dotenv()
    rows = list(csv.DictReader(open(a.queue, encoding="utf-8-sig")))
    out = collect.OUT; out.mkdir(exist_ok=True); st_path = out / "batch_state.json"
    state = json.loads(st_path.read_text(encoding="utf-8")) if st_path.exists() else {}
    done = 0
    with sync_playwright() as p:
        ctx = collect.open_ctx(p, a.headless, a.cdp)
        for r in rows:
            if done >= a.max_hotels: break
            slug = re.search(r"/([A-Za-z0-9-]+)\.h\d+\.", r["expedia_url"]).group(1).lower()
            f = out / f"{slug}.json"
            if not a.force and f.exists() and (time.time() - f.stat().st_mtime) < a.max_age_days * 86400: continue
            print(f"\n=== [{done + 1}/{a.max_hotels}] {r['name']} ===")
            page = ctx.new_page()
            try:
                ok = collect.collect_one(page, r["expedia_url"], a, affiliate_url=r.get("affiliate_url") or None)
                state[r["expedia_id"]] = {"status": "ok" if ok else "skipped", "at": dt.datetime.now().isoformat(timespec="seconds")}
            except Exception as e:
                print("오류:", e); state[r["expedia_id"]] = {"status": "fail", "error": str(e)[:200], "at": dt.datetime.now().isoformat(timespec="seconds")}
            finally: page.close()
            st_path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8"); done += 1
            time.sleep(random.uniform(a.sleep * 0.5, a.sleep * 1.5))
        if not a.cdp: ctx.close()
    ok = sum(1 for v in state.values() if v["status"] == "ok")
    print(f"\n이번 실행 {done}곳 처리. 누적 성공 {ok}곳 / 대기열 {len(rows)}곳 (상태: out/batch_state.json)")

if __name__ == "__main__": main()
