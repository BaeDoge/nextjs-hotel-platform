"""Expedia Creator Toolbox 링크 생성과 추적 URL 검증."""
from __future__ import annotations

import json
import pathlib
import re
import time
from urllib.parse import urlsplit, urlunsplit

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


def is_expedia_page(page) -> bool:
    """페이지가 Expedia Group 도메인에서 열렸는지 확인한다."""
    try:
        host = (urlsplit(page.url).hostname or "").lower()
    except ValueError:
        return False
    return host == "expedia.com" or host.endswith(".expedia.com")


def _visible_get_link(page):
    """페이지 또는 iframe에서 노출된 Get Link 컨트롤을 찾는다."""
    for frame in page.frames:
        locators = (
            frame.get_by_role("button", name=GET_LINK_RE),
            frame.get_by_role("link", name=GET_LINK_RE),
            frame.locator("button, [role='button'], a").filter(has_text=GET_LINK_RE),
            frame.get_by_text(GET_LINK_RE),
        )
        for locator in locators:
            try:
                total = min(locator.count(), 12)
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
    """Creator Toolbox의 Get Link 컨트롤이 실제로 표시된 Expedia 탭을 찾는다."""
    for candidate in reversed(context.pages):
        if not is_expedia_page(candidate):
            continue
        try:
            if _visible_get_link(candidate) is not None:
                return candidate
        except Exception:
            continue
    return fallback_page


def _wait_for_get_link(context, preferred_page, timeout_seconds=25):
    """요청한 숙소 페이지에서 툴바가 표시될 때까지 기다린다.

    다른 Expedia 탭의 Get Link를 클릭하면 현재 숙소가 아닌 홈페이지나
    이전 숙소의 링크가 만들어질 수 있으므로, 반드시 현재 숙소 탭만 확인한다.
    """
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            if preferred_page.is_closed():
                break
            button = _visible_get_link(preferred_page)
            if button is not None:
                return preferred_page, button
            preferred_page.wait_for_timeout(500)
        except Exception:
            time.sleep(0.5)
    return preferred_page, None


def _display_url(value: str) -> str:
    """로그에 URL 쿼리/프래그먼트(토큰 등이 들어갈 수 있음)를 노출하지 않는다."""
    try:
        parsed = urlsplit(value)
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    except ValueError:
        return value.split("?", 1)[0].split("#", 1)[0]


def _watch_creator_tabs(context):
    """Creator Toolbox 설정 중 생성되는 새 탭과 주소 이동을 기록한다."""
    watched = set()
    subscriptions = []

    def watch(candidate):
        marker = id(candidate)
        if marker in watched:
            return
        watched.add(marker)
        try:
            print(f"  [브라우저 탭 생성] {_display_url(candidate.url)}")
        except Exception:
            pass

        def on_navigate(frame):
            try:
                if frame == candidate.main_frame:
                    print(f"  [브라우저 탭 이동] {_display_url(candidate.url)}")
            except Exception:
                pass

        def on_page_error(error):
            print(f"  [브라우저 페이지 오류] {str(error)[:240]}")

        def on_request_failed(request):
            try:
                failure = request.failure or "unknown"
                # Navigation cancellations and ordinary analytics timeouts are
                # noisy and do not explain why the Toolbox popup stayed blank.
                if failure == "net::ERR_ABORTED":
                    return
                print(
                    "  [브라우저 요청 실패] "
                    f"{request.method} {_display_url(request.url)} | {failure[:160]}"
                )
            except Exception:
                pass

        candidate.on("framenavigated", on_navigate)
        candidate.on("pageerror", on_page_error)
        candidate.on("requestfailed", on_request_failed)
        subscriptions.append((candidate, on_navigate, on_page_error, on_request_failed))

    def stop():
        try:
            context.remove_listener("page", watch)
        except Exception:
            pass
        for candidate, on_navigate, on_page_error, on_request_failed in subscriptions:
            for event, handler in (
                ("framenavigated", on_navigate),
                ("pageerror", on_page_error),
                ("requestfailed", on_request_failed),
            ):
                try:
                    candidate.remove_listener(event, handler)
                except Exception:
                    pass

    for candidate in context.pages:
        watch(candidate)
    context.on("page", watch)
    return stop


def _save_toolbox_diagnostics(context, preferred_page):
    """실패 원인 확인을 위해 about:blank를 포함한 모든 탭의 화면과 DOM을 저장한다."""
    output = pathlib.Path("out") / "debug" / "creator_toolbox"
    output.mkdir(parents=True, exist_ok=True)
    print("Creator Toolbox 진단 정보:")
    tabs = []
    for index, candidate in enumerate(context.pages, 1):
        try:
            title = candidate.title()
            url = candidate.url
            frames = [frame.url for frame in candidate.frames]
            print(f"  탭 {index}: {title[:70]} | {_display_url(url)}")
            print(f"    프레임: {[_display_url(item) for item in frames[:8]]}")
            record = {
                "index": index,
                "title": title,
                "url": _display_url(url),
                "frames": [_display_url(item) for item in frames],
                "is_closed": candidate.is_closed(),
            }
            tabs.append(record)
            # Include Creator dashboard and about:blank tabs, not only Expedia.
            candidate.screenshot(
                path=str(output / f"tab-{index}.png"),
                full_page=False,
                timeout=10000,
            )
            (output / f"tab-{index}.html").write_text(
                candidate.content(),
                encoding="utf-8",
            )
        except Exception as exc:
            print(f"  탭 {index}: 진단 저장 실패 ({str(exc)[:120]})")
            tabs.append({"index": index, "error": str(exc)[:240]})
    (output / "tabs.json").write_text(
        json.dumps(tabs, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"  모든 탭의 화면·HTML·목록 저장 위치: {output.resolve()}")
    print("  HTML/화면에는 계정 정보가 포함될 수 있으니 공유 전에 개인정보를 확인하세요.")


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


def create_affiliate_link(
    page,
    hotel_url: str,
    *,
    prompt_setup: bool = True,
    reuse_current_page: bool = False,
) -> str | None:
    """호텔 페이지에서 Creator Toolbox의 Get Link를 눌러 추적 링크를 가져온다.

    최초 한 번은 사용자가 Creator 계정 로그인과 Toolbox 활성화를 끝내야 한다.
    Expedia 안내에 따라 이미 열려 있던 숙소 페이지를 다시 로드해 툴바를 주입한다.
    CAPTCHA나 접근 제한은 우회하지 않고, 링크 확인에 실패하면 None을 반환한다.
    """
    if not reuse_current_page or page.url != hotel_url:
        page.goto(hotel_url, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(1800)
    target_page = page
    button = _visible_get_link(target_page)

    if button is None and prompt_setup:
        print()
        print("Expedia Creator Toolbox를 연결해야 합니다.")
        print("열린 자동화 Chrome에서 Creator 계정 로그인과 다음 설정을 완료해 주세요.")
        print("  1. Tool Settings에서 Creator Toolbox를 On으로 설정")
        print("  2. Creator Toolbox 탭에서 Expedia 사이트 선택")
        print("  3. Open Creator Toolbox를 눌러 Expedia 페이지 열기")
        print("  4. Expedia 페이지 상단에 남색 Creator Toolbox 막대가 나타나는지 확인")
        print("설정 후 이 터미널로 돌아와 Enter를 누르면 숙소 페이지를 자동 새로고침합니다.")
        # Open Creator Toolbox may create a separate tab or popup. Record its
        # initial about:blank URL and any subsequent navigation before proceeding.
        stop_watching = _watch_creator_tabs(page.context)
        try:
            setup_page = page.context.new_page()
            setup_page.goto(
                CREATOR_DASHBOARD_URL,
                wait_until="domcontentloaded",
                timeout=60000,
            )
        except Exception as exc:
            print(f"Creator 대시보드를 열지 못했습니다: {exc}")

        try:
            input("Creator Toolbox 설정을 마친 뒤 Enter: ")
        except (EOFError, KeyboardInterrupt):
            stop_watching()
            return None
        finally:
            stop_watching()

        # Some web launch flows create about:blank first and navigate it later.
        # Give that popup a short settling window and report if it remains blank.
        blank_pages = [
            candidate for candidate in page.context.pages
            if not candidate.is_closed() and candidate.url == "about:blank"
        ]
        for candidate in blank_pages:
            try:
                candidate.wait_for_timeout(3500)
                print(
                    "  [Creator Toolbox 팝업 확인] "
                    f"{_display_url(candidate.url)}"
                    + (" (주소 이동 없이 about:blank 유지)" if candidate.url == "about:blank" else "")
                )
            except Exception:
                pass

        # Expedia says pages that were already open in the background must be
        # refreshed after enabling the Toolbox. This was missing previously.
        try:
            if not page.is_closed() and page.url == hotel_url:
                print("Creator Toolbox 적용을 위해 기존 Expedia 숙소 페이지를 새로고침합니다.")
                page.reload(wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2200)
            elif not page.is_closed():
                page.goto(hotel_url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2200)
        except Exception as exc:
            print(f"Expedia 숙소 페이지 새로고침 실패: {exc}")
            return None

        target_page, button = _wait_for_get_link(page.context, page, timeout_seconds=25)
        if button is None:
            _save_toolbox_diagnostics(page.context, target_page)
            print("Expedia 페이지에서 Creator Toolbox 막대를 확인하지 못했습니다.")
            print("페이지 새로고침 후에도 표시되지 않아 자동 수집을 중단합니다.")
            print("Expedia Creator Toolbox 설정 상태와 계정 이메일을 확인해 주세요.")
            return None

    if button is None:
        # A pre-activated Toolbox may need a little longer to inject its bar.
        target_page, button = _wait_for_get_link(
            page.context,
            target_page,
            timeout_seconds=8,
        )

    if button is None:
        _save_toolbox_diagnostics(page.context, target_page)
        print("Creator Toolbox의 Get Link 버튼을 찾지 못했습니다.")
        return None

    try:
        button.click(timeout=15000)
        target_page.wait_for_timeout(1200)
    except Exception as exc:
        print(f"Get Link 실행에 실패했습니다: {exc}")
        _save_toolbox_diagnostics(page.context, target_page)
        return None

    tracked_url = _read_clipboard(target_page)
    if not is_affiliate_url(tracked_url):
        print("클립보드에서 유효한 Expedia 추적 링크를 확인하지 못했습니다.")
        print("일반 Expedia 주소를 제휴 링크로 간주하지 않고 이 숙소를 건너뜁니다.")
        _save_toolbox_diagnostics(page.context, target_page)
        return None
    print("Expedia 추적 링크 확인 완료.")
    return tracked_url
