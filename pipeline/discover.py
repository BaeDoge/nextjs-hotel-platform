"""Expedia 목적지 검색 결과에서 추천 숙소를 찾고 Creator 추적 링크를 생성한다."""
from __future__ import annotations
import argparse, csv, datetime as dt, os, pathlib, re, urllib.parse as up
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from affiliate import create_affiliate_link, is_affiliate_url
from collect import dump, open_ctx
from sources import looks_blocked, pause

FIELDS = ["expedia_id", "name", "expedia_url", "affiliate_url"]
HOTEL_RE = re.compile(r"/([A-Za-z0-9-]+)\.h(\d+)\.Hotel-Information", re.I)


def save_queue(output: pathlib.Path, rows: list[dict]) -> None:
    """확인된 제휴 링크를 매번 원자적으로 저장해 중간 실패에도 보존한다."""
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + ".tmp")
    with temp.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
        file.flush()
    temp.replace(output)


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


def env_max_hotels() -> int:
    try:
        return max(1, int(os.getenv("DISCOVER_MAX_HOTELS", "20")))
    except (TypeError, ValueError):
        print("DISCOVER_MAX_HOTELS 값이 올바르지 않아 기본값 20을 사용합니다.")
        return 20


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", required=True, help="도시 또는 지역명")
    parser.add_argument("--out", required=True, help="내부 대기열 CSV 경로")
    parser.add_argument("--max", type=int, default=env_max_hotels(), help="추천 숙소 최대 수")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    if args.max < 1:
        parser.error("--max는 1 이상이어야 합니다.")

    output = pathlib.Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Remove stale records from an earlier run before starting a new destination search.
    save_queue(output, [])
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

                # CAPTCHA는 우회하지 않는다. 사용자가 자동화 브라우저에서 직접
                # 확인을 완료한 경우에만 현재 페이지에서 동일 숙소의 링크를 한 번 재시도한다.
                if not is_affiliate_url(tracked_url) and not args.headless and looks_blocked(page):
                    print("  Expedia 보안 확인 화면이 감지됐습니다.")
                    try:
                        input("  브라우저에서 직접 보안 확인을 완료한 뒤 Enter를 누르세요: ")
                    except (EOFError, KeyboardInterrupt):
                        print("  보안 확인이 완료되지 않아 여기서 중단합니다.")
                    else:
                        if looks_blocked(page):
                            print("  보안 확인 화면이 아직 남아 있어 중단합니다.")
                        else:
                            print("  보안 확인이 끝난 것을 확인했습니다. 현재 숙소에서 링크를 한 번 더 확인합니다.")
                            tracked_url = create_affiliate_link(
                                page,
                                hotel_url,
                                prompt_setup=False,
                                reuse_current_page=True,
                            )

                if not is_affiliate_url(tracked_url):
                    print("  Creator Toolbox 링크 생성에 실패했습니다.")
                    print(f"  지금까지 확인된 제휴 링크: {len(rows)}곳")
                    print(f"  부분 대기열 저장 위치: {output}")
                    print("  현재 숙소부터 이후 숙소는 다음 실행에서 다시 처리할 수 있습니다.")
                    return 3

                rows.append({
                    "expedia_id": hotel_id,
                    "name": hotel_name,
                    "expedia_url": hotel_url,
                    "affiliate_url": tracked_url,
                })
                save_queue(output, rows)
                print(f"  확인된 제휴 링크 저장: {len(rows)}/{len(found)}곳")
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
