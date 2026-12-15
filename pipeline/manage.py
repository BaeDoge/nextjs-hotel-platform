"""Stay-at 수집 파이프라인 통합 터미널 메뉴.

Windows와 macOS/Linux 터미널에서 방향키(↑/↓)와 Enter로 기능을 선택한다.
기존 collect.py, discover.py, batch.py 등 CLI 스크립트와 옵션은 그대로 유지한다.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path


PIPELINE_DIR = Path(__file__).resolve().parent
TOOLS_DIR = PIPELINE_DIR / "tools"

MAIN_MENU = [
    "호텔 한 곳 수집",
    "지역 숙소 발굴",
    "발굴 후 대기열 일괄 수집",
    "대기열 일괄 수집",
    "기존 숙소 정보 갱신",
    "제휴 링크 관리",
    "Creator Toolbox 이미지 수집",
    "네이버 검색 API 연결 확인",
    "배치 실행 현황",
    "테스트 실행",
    "Chrome CDP 브라우저 실행 (Windows)",
    "종료",
]

MODE_OPTIONS = [
    "로컬 JSON 저장만 (--dry-run, Supabase 업로드 안 함)",
    "Supabase 업로드 (기본 품질 기준 적용)",
    "Supabase 강제 게시 (--publish, 품질 기준 우회)",
]


def clear_screen() -> None:
    if sys.stdout.isatty():
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def read_key() -> str:
    """터미널에서 방향키, Enter, Q 입력을 표준 키 이름으로 변환한다."""
    if os.name == "nt":
        import msvcrt

        key = msvcrt.getwch()
        if key in ("\x00", "\xe0"):
            extended = msvcrt.getwch()
            return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(extended, "other")
        if key in ("\r", "\n"):
            return "enter"
        if key.lower() in ("q", "\x1b"):
            return "back"
        if key == "\x03":
            raise KeyboardInterrupt
        return "other"

    import select
    import termios
    import tty

    fd = sys.stdin.fileno()
    previous = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        key = os.read(fd, 1)
        if key == b"\x03":
            raise KeyboardInterrupt
        if key in (b"\r", b"\n"):
            return "enter"
        if key in (b"q", b"Q", b"\x1b"):
            if key == b"\x1b" and select.select([fd], [], [], 0.04)[0]:
                sequence = os.read(fd, 2)
                if sequence in (b"[A", b"OA"):
                    return "up"
                if sequence in (b"[B", b"OB"):
                    return "down"
                return "other"
            return "back"
        if key == b"\x1b":
            return "back"
        return "other"
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


def choose(title: str, options: list[str], *, allow_back: bool = True) -> int | None:
    """방향키 메뉴. 비대화형 입력에서는 번호 선택 방식으로 동작한다."""
    if not options:
        return None
    selected = 0

    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(f"\n{title}")
        for index, option in enumerate(options, 1):
            print(f"  {index}. {option}")
        while True:
            raw = input("번호를 입력하세요 (뒤로: 0): ").strip()
            if allow_back and raw == "0":
                return None
            try:
                value = int(raw) - 1
                if 0 <= value < len(options):
                    return value
            except ValueError:
                pass
            print("올바른 번호를 입력하세요.")

    while True:
        clear_screen()
        print(f"Stay-at | {title}\n")
        for index, option in enumerate(options):
            marker = "▶" if index == selected else " "
            print(f" {marker} {option}")
        print("\n↑/↓ 이동  Enter 선택  Q 뒤로/종료")
        key = read_key()
        if key == "up":
            selected = (selected - 1) % len(options)
        elif key == "down":
            selected = (selected + 1) % len(options)
        elif key == "enter":
            return selected
        elif key == "back" and allow_back:
            return None


def ask(label: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    value = input(f"{label}{hint}: ").strip()
    return value or default


def ask_int(label: str, default: int, minimum: int = 0) -> int:
    while True:
        raw = ask(label, str(default))
        try:
            value = int(raw)
            if value >= minimum:
                return value
        except ValueError:
            pass
        print(f"{minimum} 이상의 정수를 입력하세요.")


def ask_float(label: str, default: float, minimum: float = 0.0) -> float:
    while True:
        raw = ask(label, str(default))
        try:
            value = float(raw)
            if value >= minimum:
                return value
        except ValueError:
            pass
        print(f"{minimum} 이상의 숫자를 입력하세요.")


def mode_flags() -> list[str]:
    selected = choose("저장 및 게시 방식", MODE_OPTIONS, allow_back=False)
    if selected == 0:
        return ["--dry-run"]
    if selected == 2:
        return ["--publish"]
    return []


def evidence_flag() -> list[str]:
    selected = choose(
        "후기 분석 근거 문구",
        ["저장함 (--evidence)", "집계만 저장 (기본값)"],
        allow_back=False,
    )
    return ["--evidence"] if selected == 0 else []


def run_script(script: str, args: list[str] | None = None) -> int:
    path = PIPELINE_DIR / script
    if not path.is_file():
        print(f"실행 파일을 찾을 수 없습니다: {path}")
        return 2
    command = [sys.executable, str(path), *(args or [])]
    print("\n실행:", subprocess.list2cmdline(command) if os.name == "nt" else " ".join(command))
    try:
        result = subprocess.run(command, cwd=PIPELINE_DIR, check=False)
        print(f"\n종료 코드: {result.returncode}")
        return result.returncode
    except KeyboardInterrupt:
        print("\n사용자 요청으로 실행을 중단했습니다.")
        return 130


def pause() -> None:
    try:
        input("\nEnter를 누르면 메뉴로 돌아갑니다...")
    except (EOFError, KeyboardInterrupt):
        pass


def collect_one() -> None:
    url = ask("Expedia 숙소 URL 또는 Creator 제휴 링크")
    if not url:
        print("URL이 입력되지 않았습니다.")
        return
    flags = mode_flags() + evidence_flag()
    run_script("collect.py", ["--expedia-url", url, *flags])


def discover() -> tuple[str, int] | None:
    destination = ask("목적지 (도시, 지역, 국가)", "Osaka, Osaka Prefecture, Japan")
    region_id = ask("Expedia region ID", "2697")
    queue = ask("대기열 CSV 경로", "queue/osaka.csv")
    maximum = ask_int("최대 발굴 숙소 수", 300, minimum=1)
    code = run_script(
        "discover.py",
        ["--destination", destination, "--region-id", region_id, "--out", queue, "--max", str(maximum)],
    )
    return (queue, code) if code == 0 else None


def batch_collect(queue: str | None = None) -> None:
    queue = queue or ask("대기열 CSV 경로", "queue/osaka.csv")
    maximum = ask_int("이번 실행 최대 숙소 수", 10, minimum=1)
    delay = ask_float("숙소 사이 평균 대기 시간(초)", 20)
    flags = mode_flags() + evidence_flag()
    run_script(
        "batch.py",
        ["--queue", queue, "--max-hotels", str(maximum), "--sleep", str(delay), *flags],
    )


def discover_then_batch() -> None:
    result = discover()
    if not result:
        print("숙소 발굴이 완료되지 않아 일괄 수집을 실행하지 않았습니다.")
        return
    queue, _ = result
    print("\n발굴이 완료되었습니다. 새 대기열을 수집합니다.")
    print("주의: discover.py가 추가한 숙소에는 Creator 제휴 링크가 비어 있을 수 있습니다.")
    print("수익 추적이 필요한 경우 Creator Toolbox에서 발급한 링크를 확인한 뒤 업로드하세요.")
    batch_collect(queue)


def refresh() -> None:
    older = ask_float("갱신 기준 일수", 14)
    maximum = ask_int("이번 실행 최대 숙소 수", 20, minimum=1)
    flags = mode_flags() + evidence_flag()
    run_script(
        "refresh.py",
        ["--older-than", str(older), "--max-hotels", str(maximum), *flags],
    )


def manage_links() -> None:
    selected = choose(
        "제휴 링크 관리",
        ["필요한 제휴 링크 목록 생성 (todo)", "입력한 제휴 링크 반영 (apply)", "뒤로"],
        allow_back=False,
    )
    if selected == 0:
        run_script("links.py", ["todo"])
    elif selected == 1:
        run_script("links.py", ["apply"])


def show_batch_state() -> None:
    path = PIPELINE_DIR / "out" / "batch_state.json"
    if not path.exists():
        print("배치 상태 파일이 없습니다. batch.py를 실행하면 생성됩니다.")
        return
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"상태 파일을 읽지 못했습니다: {exc}")
        return
    if not isinstance(state, dict):
        print("상태 파일 형식이 올바르지 않습니다.")
        return

    counts = Counter(
        str(value.get("status", "unknown"))
        for value in state.values()
        if isinstance(value, dict)
    )
    print(f"\n총 기록: {sum(counts.values())}개 숙소")
    for status, count in sorted(counts.items()):
        print(f"  {status:<24} {count:>5}")

    recent = sorted(
        (
            (str(value.get("updated_at", "")), hotel_id, value)
            for hotel_id, value in state.items()
            if isinstance(value, dict)
        ),
        reverse=True,
    )[:8]
    if recent:
        print("\n최근 처리 내역")
        for timestamp, hotel_id, value in recent:
            print(f"  {timestamp or '-':<28} {hotel_id:<14} {value.get('status', 'unknown')}")


def run_tests() -> None:
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
    result = subprocess.run(command, cwd=PIPELINE_DIR, check=False)
    print(f"\n종료 코드: {result.returncode}")


def run_image_crawler() -> None:
    script = TOOLS_DIR / "expedia_creator_image_crawler.py"
    if not script.is_file():
        print(f"이미지 수집 도구를 찾을 수 없습니다: {script}")
        return
    run_script(str(script.relative_to(PIPELINE_DIR)))


def launch_chrome_cdp() -> None:
    if os.name != "nt":
        print("이 실행 도구는 Windows용입니다. Chrome을 --remote-debugging-port=9222 옵션으로 실행하세요.")
        return
    script = TOOLS_DIR / "chrome_cdp.bat"
    if not script.is_file():
        print(f"실행 파일을 찾을 수 없습니다: {script}")
        return
    subprocess.Popen(["cmd", "/c", str(script)], cwd=PIPELINE_DIR)
    print("Chrome CDP 브라우저 실행 명령을 전달했습니다.")


def main() -> int:
    actions = [
        collect_one,
        discover,
        discover_then_batch,
        batch_collect,
        refresh,
        manage_links,
        run_image_crawler,
        lambda: run_script("check_naver.py"),
        show_batch_state,
        run_tests,
        launch_chrome_cdp,
    ]

    while True:
        selected = choose("수집·분석 작업 선택", MAIN_MENU, allow_back=True)
        if selected is None or selected == len(MAIN_MENU) - 1:
            print("Stay-at 파이프라인 메뉴를 종료합니다.")
            return 0
        try:
            if selected < len(actions):
                actions[selected]()
        except (KeyboardInterrupt, EOFError):
            print("\n현재 메뉴 작업을 종료했습니다.")
        except Exception as exc:
            print(f"작업 중 오류가 발생했습니다: {exc}")
        pause()


if __name__ == "__main__":
    raise SystemExit(main())
