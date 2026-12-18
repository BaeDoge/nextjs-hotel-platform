"""Stay-at 데이터 수집 메뉴."""
from __future__ import annotations
import csv, json, os, re, subprocess, sys
from collections import Counter
from pathlib import Path
from dotenv import load_dotenv

PIPELINE_DIR = Path(__file__).resolve().parent
load_dotenv(PIPELINE_DIR / ".env")
MAIN_MENU = [
    "호텔 한 곳 수집",
    "지역 숙소 자동 수집",
    "기존 숙소 정보 갱신",
    "최근 수집 결과",
    "레포지토리 push",
    "등록 숙소 삭제",
    "관리자 갱신 작업 worker 실행",
    "테스트 실행",
    "종료",
]


def discover_max_hotels() -> int:
    try:
        return max(1, int(os.getenv("DISCOVER_MAX_HOTELS", "20")))
    except (TypeError, ValueError):
        print("DISCOVER_MAX_HOTELS 값이 올바르지 않아 기본값 20을 사용합니다.")
        return 20


def clear_screen():
    if sys.stdout.isatty():
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def read_key():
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

    import select, termios, tty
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


def choose(title, options):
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
            print(f" {'▶' if index == selected else ' '} {option}")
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


def ask(label):
    return input(f"{label}: ").strip()


def run_script(script, args=None):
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


def pause():
    try:
        input("\nEnter를 누르면 메뉴로 돌아갑니다...")
    except (EOFError, KeyboardInterrupt):
        pass


def collect_one():
    url = ask("Expedia 숙소 URL 또는 Creator 제휴 링크")
    if not url:
        print("URL이 입력되지 않았습니다.")
        return
    run_script("collect.py", ["--expedia-url", url])


def discover_and_collect():
    destination = ask("도시 또는 지역명 (예: Osaka)")
    if not destination:
        print("목적지가 입력되지 않았습니다.")
        return
    slug = re.sub(r"[^\w-]+", "-", destination.lower(), flags=re.UNICODE).strip("-") or "destination"
    queue_path = f"out/queues/{slug}.csv"
    configured_maximum = discover_max_hotels()
    default_maximum = min(3, configured_maximum)
    raw_maximum = ask(f"이번 실행 최대 숙소 수 [{default_maximum}] (설정 상한 {configured_maximum})")
    try:
        maximum = int(raw_maximum) if raw_maximum else default_maximum
    except ValueError:
        print("숙소 수는 숫자로 입력해야 합니다.")
        return
    if maximum < 1 or maximum > configured_maximum:
        print(f"숙소 수는 1~{configured_maximum} 사이로 입력해 주세요.")
        return

    mode = ask("실행 모드 (1=검수용 테스트, 2=실제 DB/사이트 반영) [1]") or "1"
    if mode not in {"1", "2"}:
        print("실행 모드는 1 또는 2로 입력해 주세요.")
        return
    test_mode = mode == "1"

    print(f"\n{destination}: Expedia 추천 숙소 최대 {maximum}곳")
    print("추적 링크가 확인된 숙소만 상세 정보와 후기를 수집합니다.")
    if test_mode:
        print("테스트 모드: Supabase 업로드, 사이트용 JSON, 이미지 다운로드, Git 배포를 수행하지 않습니다.")
    else:
        print("실제 반영 모드: 검수 통과 숙소는 설정에 따라 Supabase 업로드 및 Git 배포를 진행합니다.")

    result = run_script("discover.py", ["--destination", destination, "--out", queue_path, "--max", str(maximum)])
    if result not in (0, 3):
        print("\n숙소 검색 단계에서 실패해 후속 수집을 실행하지 않았습니다.")
        return

    queue_file = PIPELINE_DIR / queue_path
    try:
        with queue_file.open("r", encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
    except OSError:
        rows = []
    ready = [row for row in rows if (row.get("affiliate_url") or "").strip()]
    if not ready:
        print("\n확인된 제휴 링크가 없어 후속 수집을 실행하지 않았습니다.")
        return

    if result == 3:
        print(f"\n일부 숙소에서 링크 생성이 중단됐지만, 확인된 {len(ready)}곳은 대기열에 저장돼 있습니다.")
        print("확인된 숙소부터 호텔 정보와 후기를 수집합니다.")
    else:
        print(f"\n제휴 링크 생성 완료: {len(ready)}곳. 호텔 정보와 후기를 수집합니다.")
    batch_args = ["--queue", queue_path, "--max-hotels", str(maximum), "--sleep", "10" if test_mode else "20"]
    if test_mode:
        batch_args.extend(["--dry-run", "--no-site-data", "--no-images", "--force"])
    run_script("batch.py", batch_args)


def refresh():
    print("제휴 링크가 저장된 숙소 중 30일 이상 지난 최대 20곳을 갱신합니다.")
    run_script("refresh.py", ["--older-than", "30", "--max-hotels", "20"])


def show_batch_state():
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
        for value in state.values() if isinstance(value, dict)
    )
    print(f"\n누적 기록: {sum(counts.values())}개 숙소")
    for status, count in sorted(counts.items()):
        print(f"  {status:<24} {count:>5}")
    recent = sorted(
        ((str(value.get("updated_at", "")), hotel_id, value)
         for hotel_id, value in state.items() if isinstance(value, dict)),
        reverse=True,
    )[:8]
    if recent:
        print("\n최근 처리 내역")
        for timestamp, hotel_id, value in recent:
            print(f"  {timestamp or '-':<28} {hotel_id:<14} {value.get('status', 'unknown')}")


def push_repository():
    from git_deploy import auto_push_enabled, deploy_pending, pending_hotel_updates

    pending = pending_hotel_updates()
    paths = pending["paths"]
    slugs = pending["slugs"]
    if not paths:
        print("\nGit에 반영되지 않은 호텔 JSON/이미지 변경 사항이 없습니다.")
        if auto_push_enabled():
            print("AUTO_PUSH=true 상태입니다. 다음 수집부터 성공한 숙소 데이터가 자동 push됩니다.")
        return

    print("\n" + "=" * 64)
    print("레포지토리 push 대기 현황")
    print("=" * 64)
    print(f"대상 숙소: {len(slugs)}곳")
    print(f"변경 파일: {len(paths)}개")
    print(f"브랜치: {pending['branch'] or '(detached HEAD)'}")
    print(f"원격: {pending['remote']}")
    if auto_push_enabled():
        print("안내: AUTO_PUSH=true입니다. 자동 push 실패 등으로 남은 변경 사항을 수동 처리할 때 사용할 수 있습니다.")

    names = pending["names"]
    for index, slug in enumerate(slugs, 1):
        print(f"  {index:>2}. {names.get(slug, slug)} ({slug})")
    for path in pending["unknown_paths"]:
        print(f"  [확인 필요] {path}")
    for path in pending["unrelated_staged"]:
        print(f"  [다른 stage 파일] {path}")

    if pending["unknown_paths"]:
        print("\n호텔 slug를 판별할 수 없는 경로가 있어 push를 중단합니다.")
        return
    if pending["unrelated_staged"]:
        print("\n다른 파일이 Git stage에 있습니다. 다른 변경 사항이 호텔 데이터 커밋에 섞이지 않도록 push를 중단합니다.")
        return
    if not slugs:
        print("\npush할 호텔 변경 사항을 찾지 못했습니다.")
        return

    print("\n위 호텔의 JSON과 이미지 변경 사항만 하나의 커밋으로 push합니다.")
    if ask("계속하려면 PUSH를 입력하세요 (취소하려면 Enter)") != "PUSH":
        print("레포지토리 push를 취소했습니다.")
        return
    deploy_pending()


def delete_registered_hotels():
    run_script("delete_hotels.py")


def run_worker():
    run_script("worker.py")


def run_tests():
    result = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=PIPELINE_DIR,
        check=False,
    )
    print(f"\n종료 코드: {result.returncode}")


def main():
    actions = [collect_one, discover_and_collect, refresh, show_batch_state, push_repository, delete_registered_hotels, run_worker, run_tests]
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
