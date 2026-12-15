"""Expedia 목적지 검색 결과에서 추천 숙소를 찾고 Creator 추적 링크를 생성한다."""
from __future__ import annotations
import argparse, csv, datetime as dt, pathlib, re, urllib.parse as up
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from affiliate import create_affiliate_link, is_affiliate_url, page_with_creator_toolbar
from collect import dump, open_ctx
from sources import pause

FIELDS = ["expedia_id", "name", "expedia_url", "affiliate_url"]
HOTEL_RE = re.compile(r"/([A-Za-z0-9-]+)\.h(\d+)\.Hotel-Information", re.I)


def collect_search_results(page, maximum):
    found, stale = {}, 0
    while len(found) < maximum and stale < 3:
        before = len(found)
        links = page.eval_on_selector_all(
            'a[href*="Hotel-Information"]',
            "els => els.map(e => e.href)",
        )
        for link in links:
            match = HOTEL_RE.search(link)
            if match:
                found.setdefault(match.group(2), match.group(1))
        stale = stale + 1 if len(found) == before else 0
        print(f"\r검색 결과에서 찾은 숙소 {min(len(found), maximum)}/{maximum}곳", end="", flush=True)
        button = page.get_by_role("button", name=re.compile(r"show more", re.I))
        try:
            if button.count():
                button.first.click(timeout=4000)
            else:
                page.mouse.wheel(0, 4500)
        except Exception:
            page.mouse.wheel(0, 4500)
        pause(page, 1600, 2600)
    print()
    return dict(list(found.items())[:maximum])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", required=True, help="도시 또는 지역명")
    parser.add_argument("--out", required=True, help="내부 대기열 CSV 경로")
    parser.add_argument("--max", type=int, default=20, help="추천 숙소 최대 수")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    if args.max < 1:
        parser.error("--max는 1 이상이어야 합니다.")

    load_dotenv()
    output = pathlib.Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    checkin = dt.date.today() + dt.timedelta(days=30)
    checkout = checkin + dt.timedelta(days=1)
    search_url = (
        "https://www.expedia.com/Hotel-Search?"
        f"destination={up.quote(args.destination)}"
        f"&startDate={checkin}&endDate={checkout}"
        "&adults=2&rooms=1&sort=RECOMMENDED"
    )

    rows = []
    with sync_playwright() as playwright:
        context = open_ctx(playwright, args.headless)
        try:
            page = context.new_page()
            page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(6500)
            found = collect_search_results(page, args.max)
            if not found and args.debug:
                dump(page, "discover")
            if not found:
                print("검색 결과에서 Expedia 숙소 상세 페이지를 찾지 못했습니다.")
                return 2

            print(f"{args.destination}: 추천 숙소 {len(found)}곳에서 Creator 추적 링크를 확인합니다.")
            for index, (hotel_id, hotel_slug) in enumerate(found.items(), 1):
                hotel_url = f"https://www.expedia.com/{hotel_slug}.h{hotel_id}.Hotel-Information"
                hotel_name = re.sub(r"^.*?-Hotels-", "", hotel_slug).replace("-", " ")
                print(f"\n[{index}/{len(found)}] {hotel_name}")
                tracked_url = create_affiliate_link(page, hotel_url, prompt_setup=(index == 1))
                page = page_with_creator_toolbar(context, page)
                if not is_affiliate_url(tracked_url):
                    print("  Creator Toolbox 링크 생성에 실패했습니다.")
                    print("  계정/툴바 연결이 확인되지 않아 나머지 숙소 발굴도 중단합니다.")
                    return 3
                rows.append({
                    "expedia_id": hotel_id,
                    "name": hotel_name,
                    "expedia_url": hotel_url,
                    "affiliate_url": tracked_url,
                })

            with output.open("w", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows)
        finally:
            context.close()

    print(f"\n제휴 링크 확인 완료: {len(rows)}/{len(found)}곳")
    if not rows:
        print("유효한 Creator 추적 링크가 없어 호텔 수집을 시작할 수 없습니다.")
        return 2
    print(f"내부 처리 목록: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
