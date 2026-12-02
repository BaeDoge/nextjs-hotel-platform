"""도시의 숙소 목록을 Expedia 검색 결과에서 모아 queue CSV로 저장한다. (다시 실행하면 새 숙소만 추가)
  uv run python discover.py --out queue/osaka.csv --max 300
  uv run python discover.py --out queue/osaka.csv --max 300 --affiliate-from <Creator 제휴 링크>
다른 도시: Expedia에서 그 도시를 검색한 주소의 regionId와 destination 값을 --region-id, --destination에 넣는다."""
import argparse, csv, datetime as dt, pathlib, re, urllib.parse as up
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from collect import dump, open_ctx
from sources import follow_redirects, pause

AFF_KEYS = ("affcid", "afflid", "affdtl", "clickref", "ref_id", "my_ad", "camref", "creativeref", "adref")
FIELDS = ["expedia_id", "name", "expedia_url", "affiliate_url"]

def affiliate_query(link):
    """Creator 제휴 링크가 이동하는 주소에서 제휴 추적 파라미터만 뽑는다 (모든 숙소에 같은 추적값을 붙이기 위함)"""
    q = up.parse_qs(up.urlparse(follow_redirects(link)).query)
    return up.urlencode({k: v[0] for k, v in q.items() if k in AFF_KEYS})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="queue/osaka.csv"); ap.add_argument("--max", type=int, default=300)
    ap.add_argument("--region-id", default="2697", help="Expedia 지역 ID (오사카=2697)")
    ap.add_argument("--destination", default="Osaka, Osaka Prefecture, Japan")
    ap.add_argument("--affiliate-from", help="Creator 제휴 링크 하나 (그 추적 파라미터를 모든 숙소 링크에 붙임)")
    ap.add_argument("--headless", action="store_true"); ap.add_argument("--debug", action="store_true"); ap.add_argument("--cdp", help="열어둔 Chrome에 붙기 (예: http://localhost:9222)")
    a = ap.parse_args(); load_dotenv()
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    rows = {r["expedia_id"]: r for r in csv.DictReader(open(out, encoding="utf-8-sig"))} if out.exists() else {}
    aq = affiliate_query(a.affiliate_from) if a.affiliate_from else ""
    d1 = dt.date.today() + dt.timedelta(days=30)
    url = f"https://www.expedia.com/Hotel-Search?destination={up.quote(a.destination)}&regionId={a.region_id}&startDate={d1}&endDate={d1 + dt.timedelta(days=1)}&adults=2&rooms=1&sort=RECOMMENDED"
    found = {}
    with sync_playwright() as p:
        ctx = open_ctx(p, a.headless, a.cdp); page = ctx.new_page()
        page.goto(url, wait_until="domcontentloaded"); page.wait_for_timeout(7000)
        stale = 0
        while len(found) < a.max and stale < 3:
            before = len(found)
            for l in page.eval_on_selector_all('a[href*="Hotel-Information"]', "els => els.map(e => e.href)"):
                m = re.search(r"/([A-Za-z0-9-]+)\.h(\d+)\.Hotel-Information", l)
                if m: found.setdefault(m.group(2), m.group(1))
            stale = stale + 1 if len(found) == before else 0
            print(f"\r찾은 숙소 {len(found)}곳", end="", flush=True)
            btn = page.get_by_role("button", name=re.compile(r"show more", re.I))
            try:
                if btn.count(): btn.first.click(timeout=4000)
                else: page.mouse.wheel(0, 4000)
            except Exception: page.mouse.wheel(0, 4000)
            pause(page, 1800, 3200)
        if not found and a.debug:
            (pathlib.Path("out") / "debug").mkdir(parents=True, exist_ok=True); dump(page, "discover")
        if not a.cdp: ctx.close()
    print()
    new = 0
    for hid, slug in found.items():
        if hid in rows: continue
        base = f"https://www.expedia.com/{slug}.h{hid}.Hotel-Information"
        rows[hid] = {"expedia_id": hid, "name": re.sub(r"^.*?-Hotels-", "", slug).replace("-", " "), "expedia_url": base, "affiliate_url": f"{base}?{aq}" if aq else ""}; new += 1
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerows(rows.values())
    print(f"새 숙소 {new}곳 추가, 목록 총 {len(rows)}곳 → {out}")
    if not found: print("숙소를 하나도 못 찾았습니다. --debug로 out/debug/discover.html을 확인하세요.")

if __name__ == "__main__": main()
