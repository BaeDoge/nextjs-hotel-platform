"""Stay-at 데이터 수집 메뉴."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent

MAIN_MENU = [
    "호텔 한 곳 수집",
    "지역 숙소 자동 수집",
    "기존 숙소 정보 갱신",
    "최근 수집 결과",
    "테스트 실행",
    "종료",
]


def clear_screen() -> None:
    if sys.stdout.isatty():
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def read_key() -> str:
    """방향키, Enter, Q 입력을 표준 키 이름으로 변환한다."""
    if os.name == "nt":
        import msvcrt
        key = msvcrt.getwch()
        if key in ("\x00", "\xe0"):
            return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), "other")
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
        if key in (b"q", b"Q"):
            return "back"
        if key == b"\x1b":
            if select.select([fd], [], [], 0.04)[0]:
                sequence = os.read(fd, 2)
                if sequence in (b"[A", b"OA"):
                    return "up"
                if sequence in (b"[B", b"OB"):
                    return "down"
            return "back"
        return "other"
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, previous)


def choose(title: str, options: list[str]) -> int | None:
    selected = 0
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(f"\n{title}")
        for index, option in enumerate(options, 1):
            print(f"  {index}. {option}")
        while True:
            raw = input("번호를 입력하세요 (종료: 0): ").strip()
            if raw == "0":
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
        print("\n↑/↓ 이동  Enter 선택  Q 종료")
        key = read_key()
        if key == "up":
            selected = (selected - 1) % len(options)
        elif key == "down":
            selected = (selected + 1) % len(options)
        elif key == "enter":
            return selected
        elif key == "back":
            return None


def ask(label: str) -> str:
    return input(f"{label}: ").strip()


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
    run_script("collect.py", ["--expedia-url", url])


def discover_and_collect() -> None:
    destination = ask("도시 또는 지역명 (예: Osaka)")
    if not destination:
        print("목적지가 입력되지 않았습니다.")
        return
    slug = re.sub(r"[^\w-]+", "-", destination.lower(), flags=re.UNICODE).strip("-") or "destination"
    queue_path = f"out/queues/{slug}.csv"
    print(f"\n{destination}의 추천 숙소를 찾고 제휴 링크를 생성합니다.")
    print("추적 링크가 확인된 숙소만 상세 정보와 후기를 수집합니다.")
    result = run_script("discover.py", ["--destination", destination, "--out", queue_path, "--max", "20"])
    if result != 0:
        print("\n제휴 링크가 준비된 숙소가 없어 후속 수집을 실행하지 않았습니다.")
        return
    print("\n발굴과 제휴 링크 생성이 끝났습니다. 호텔 정보를 수집합니다.")
    run_script("batch.py", ["--queue", queue_path, "--max-hotels", "20", "--sleep", "20"])


def refresh() -> None:
    print("제휴 링크가 저장된 기존 숙소 중 30일 이상 지난 최대 20곳을 갱신합니다.")
    run_script("refresh.py", ["--older-than", "30", "--max-hotels", "20"])


def show_batch_state() -> None:
    path = PIPELINE_DIR / "out" / "batch_state.json"
    if not path.exists():
        print("아직 수집 이력이 없습니다.")
        return
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"수집 이력을 읽지 못했습니다: {exc}")
        return
    if not isinstance(state, dict):
        print("수집 이력 형식이 올바르지 않습니다.")
        return
    counts = Counter(
        str(value.get("status", "unknown"))
        for value in state.values()
        if isinstance(value, dict)
    )
    print(f"\n누적 기록: {sum(counts.values())}개 숙소")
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


def main() -> int:
    actions = [collect_one, discover_and_collect, refresh, show_batch_state, run_tests]
    while True:
        selected = choose("수집 작업 선택", MAIN_MENU)
        if selected is None or selected == len(MAIN_MENU) - 1:
            print("Stay-at 수집 메뉴를 종료합니다.")
            return 0
        try:
            actions[selected]()
        except (KeyboardInterrupt, EOFError):
            print("\n현재 작업을 종료했습니다.")
        except Exception as exc:
            print(f"작업 중 오류가 발생했습니다: {exc}")
        pause()


if __name__ == "__main__":
    raise SystemExit(main())
