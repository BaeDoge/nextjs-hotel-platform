"""Expedia Creator Toolbox 링크 생성과 추적 URL 검증."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

CREATOR_DASHBOARD_URL = "https://creator.expediagroup.com/app/dash"
GET_LINK_RE = re.compile(r"get\s*link", re.IGNORECASE)


def is_affiliate_url(url: str | None) -> bool:
    """Expedia 도메인의 추적 링크 형식인지 확인한다."""
    value = (url or "").strip()
    if not value:
        return False
    try:
        parsed = urlsplit(value)
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    if parsed.scheme.lower() != "https" or not (
        host == "expedia.com" or host.endswith(".expedia.com")
    ):
        return False
    return "/affiliates/" in parsed.path.lower() or "affcid=" in parsed.query.lower()


def _visible_get_link(page):
    """페이지 또는 iframe에서 노출된 Get Link 컨트롤을 찾는다."""
    for frame in page.frames:
        locators = (
            frame.get_by_role("button", name=GET_LINK_RE),
            frame.get_by_role("link", name=GET_LINK_RE),
            frame.get_by_text(GET_LINK_RE),
        )
        for locator in locators:
            try:
                total = min(locator.count(), 8)
            except Exception:
                continue
            for index in range(total):
                item = locator.nth(index)
                try:
                    if item.is_visible():
                        return item
                except Exception:
                    continue
    return None


def page_with_creator_toolbar(context, fallback_page=None):
    """Creator Toolbox가 실제로 표시된 Expedia 탭을 돌려준다."""
    for candidate in reversed(context.pages):
        try:
            if _visible_get_link(candidate) is not None:
                return candidate
        except Exception:
            continue
    return fallback_page


def _read_clipboard(page) -> str:
    """Creator Toolbox가 복사한 클립보드 값을 읽는다."""
    try:
        host = urlsplit(page.url).hostname or "www.expedia.com"
        page.context.grant_permissions(
            ["clipboard-read", "clipboard-write"],
            origin=f"https://{host}",
        )
    except Exception:
        pass
    try:
        return (page.evaluate("() => navigator.clipboard.readText()") or "").strip()
    except Exception:
        return ""


def create_affiliate_link(page, hotel_url: str, *, prompt_setup: bool = True) -> str | None:
    """호텔 페이지에서 Creator Toolbox의 Get Link를 눌러 추적 링크를 가져온다.

    최초 한 번은 사용자가 Creator 계정 로그인과 Toolbox 활성화를 끝내야 한다.
    CAPTCHA나 접근 제한은 우회하지 않고, 링크 확인에 실패하면 None을 반환한다.
    """
    page.goto(hotel_url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(1800)
    target_page = page
    button = _visible_get_link(target_page)

    if button is None and prompt_setup:
        print()
        print("Expedia Creator Toolbox를 처음 연결해야 합니다.")
        print("새 브라우저 탭에서 Creator 계정에 로그인한 뒤 다음을 설정해 주세요.")
        print("  1. Tool Settings에서 Creator Toolbox를 On으로 변경")
        print("  2. Creator Toolbox 탭에서 Expedia 사이트 선택")
        print("  3. Open Creator Toolbox를 눌러 Expedia 페이지 열기")
        print("설정이 끝나면 이 터미널로 돌아와 Enter를 눌러 주세요.")
        try:
            setup_page = page.context.new_page()
            setup_page.goto(CREATOR_DASHBOARD_URL, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:
            print(f"Creator 대시보드를 열지 못했습니다: {exc}")
        try:
            input("Creator Toolbox 설정을 마친 뒤 Enter: ")
        except (EOFError, KeyboardInterrupt):
            return None

        target_page = page_with_creator_toolbar(page.context, page)
        try:
            if target_page.url != hotel_url:
                target_page.goto(hotel_url, wait_until="domcontentloaded", timeout=60000)
                target_page.wait_for_timeout(1500)
        except Exception as exc:
            print(f"Creator Toolbox가 열린 Expedia 페이지를 준비하지 못했습니다: {exc}")
            return None
        button = _visible_get_link(target_page)

    if button is None:
        print("Creator Toolbox의 Get Link 버튼을 찾지 못했습니다.")
        print("링크를 만들지 못했으므로 이 숙소는 수집하지 않습니다.")
        return None
    try:
        button.click(timeout=15000)
        target_page.wait_for_timeout(900)
    except Exception as exc:
        print(f"Get Link 실행에 실패했습니다: {exc}")
        return None

    tracked_url = _read_clipboard(target_page)
    if not is_affiliate_url(tracked_url):
        print("클립보드에서 유효한 Expedia 추적 링크를 확인하지 못했습니다.")
        print("일반 Expedia 주소를 제휴 링크로 간주하지 않고 이 숙소를 건너뜁니다.")
        return None
    print("Expedia 추적 링크 확인 완료.")
    return tracked_url
