"""대기열 숙소를 순차 수집하고 단계별 처리 상태를 기록한다.

예시:
  uv run python batch.py --queue queue/osaka.csv --max-hotels 10 --dry-run
  uv run python batch.py --queue queue/osaka.csv --max-hotels 20
  uv run python batch.py --queue queue/osaka.csv --max-hotels 20 --publish

상태 파일은 pipeline/out/batch_state.json에 원자적으로 저장한다.
예전의 단일 status=ok 기록은 업로드 성공 여부를 보장하지 않으므로 완료 건너뛰기에 사용하지 않는다.
"""
import argparse
import csv
import datetime as dt
import json
import os
import random
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

import collect
from affiliate import is_affiliate_url


HOTEL_URL_RE = re.compile(r"/([A-Za-z0-9-]+)\.h(\d+)\.Hotel-Information", re.I)


def now_iso():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def load_state(path):
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"상태 파일을 읽지 못했습니다: {path} ({exc})") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"상태 파일 형식이 올바르지 않습니다: {path}")
    return data


def save_state(path, state):
    """중간 종료 시에도 이전 상태 파일이 손상되지 않도록 임시 파일 교체 방식으로 저장한다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def stage_ok(record, name):
    stage = (record.get("stages") or {}).get(name) or {}
    return isinstance(stage, dict) and stage.get("ok") is True


def is_fresh(record, row, args, now=None):
    """현재 요청 모드에 필요한 마지막 단계가 성공했고 입력 링크도 동일할 때만 건너뛴다."""
    if not isinstance(record, dict):
        return False
    if record.get("expedia_url") != row["expedia_url"]:
        return False
    if (record.get("affiliate_url") or "") != (row.get("affiliate_url") or ""):
        return False
    try:
        updated = dt.datetime.fromisoformat(record.get("updated_at", "").replace("Z", "+00:00"))
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return False
    now = now or dt.datetime.now(dt.timezone.utc)
    if args.max_age_days <= 0:
        return False
    if (now - updated).total_seconds() > args.max_age_days * 86400:
        return False

    if args.dry_run:
        return stage_ok(record, "raw_backup")
    if args.publish:
        return stage_ok(record, "supabase_publish")
    return stage_ok(record, "supabase_upload")


def is_publishable_result(result):
    """Only quality-approved and successfully uploaded hotels can enter Git deployment."""
    if not result or result.get("_quarantined"):
        return False
    pipeline = result.get("_pipeline") or {}
    upload = pipeline.get("supabase_upload") or {}
    return upload.get("ok") is True


def state_from_result(row, result, attempt, started_at, finished_at, args):
    pipeline = (result or {}).get("_pipeline") or {}

    if result and result.get("_quarantined"):
        validation = pipeline.get("validation") or {"status": "quarantined", "ok": False}
        return {
            "status": "quarantined",
            "expedia_url": row["expedia_url"],
            "affiliate_url": row.get("affiliate_url") or "",
            "hotel_slug": (result.get("info") or {}).get("slug"),
            "affiliate_link_status": "tracked_format_valid",
            "attempt": attempt,
            "started_at": started_at,
            "updated_at": finished_at,
            "stages": {
                "collection": {"status": "completed", "ok": True},
                "validation": validation,
                "quarantine_report": {"status": "saved", "ok": True},
                "raw_backup": {"status": "not_created", "ok": False},
                "local_data": {"status": "blocked_by_validation", "ok": False},
                "supabase_upload": {"status": "blocked_by_validation", "ok": False},
                "supabase_publish": {"status": "blocked_by_validation", "ok": False},
                "revalidation": {"status": "not_run", "ok": False},
            },
        }

    raw = pipeline.get("raw_backup") or {"status": "saved", "ok": bool(result)}
    local = pipeline.get("local_data") or {"status": "unknown", "ok": False}
    upload = pipeline.get("supabase_upload") or {"status": "unknown", "ok": False}
    publish = pipeline.get("supabase_publish") or {"status": "unknown", "ok": False}
    revalidation = pipeline.get("revalidation") or {"status": "unknown", "ok": False}

    if not result:
        status = "insufficient_data"
    elif upload.get("ok"):
        status = "published" if publish.get("ok") else "uploaded_unpublished"
    elif upload.get("status") in ("failed", "invalid_credentials"):
        status = "upload_failed"
    else:
        status = "collected"

    return {
        "status": status,
        "expedia_url": row["expedia_url"],
        "affiliate_url": row.get("affiliate_url") or "",
        "hotel_slug": ((result or {}).get("info") or {}).get("slug"),
        "affiliate_link_status": "tracked_format_valid",
        "attempt": attempt,
        "started_at": started_at,
        "updated_at": finished_at,
        "stages": {
            "collection": {"status": "completed" if result else "insufficient_data", "ok": bool(result)},
            "validation": pipeline.get("validation") or {"status": "not_passed", "ok": False},
            "raw_backup": raw,
            "local_data": local,
            "supabase_upload": upload if not args.dry_run else {"status": "dry_run", "ok": False},
            "supabase_publish": publish if not args.dry_run else {"status": "dry_run", "ok": False},
            "revalidation": revalidation if not args.dry_run else {"status": "dry_run", "ok": False},
        },
    }


def env_max_hotels() -> int:
    try:
        return max(1, int(os.getenv("DISCOVER_MAX_HOTELS", "20")))
    except (TypeError, ValueError):
        print("DISCOVER_MAX_HOTELS 값이 올바르지 않아 기본값 20을 사용합니다.")
        return 20


def main():
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--queue", default="queue/osaka.csv")
    ap.add_argument("--max-hotels", type=int, default=env_max_hotels(), help="이번 실행에서 실제 처리할 숙소 수")
    ap.add_argument("--max-age-days", type=float, default=14, help="동일 링크로 완료한 숙소를 다시 처리하지 않는 기간")
    ap.add_argument("--sleep", type=float, default=20, help="숙소 사이 평균 대기(초)")
    ap.add_argument("--force", action="store_true", help="최근 완료 여부와 관계없이 다시 수집")
    collect.add_common(ap)
    a = ap.parse_args()
    if a.max_hotels < 1:
        ap.error("--max-hotels는 1 이상이어야 합니다.")
    if a.max_age_days < 0:
        ap.error("--max-age-days는 0 이상이어야 합니다.")
    if a.sleep < 0:
        ap.error("--sleep은 0 이상이어야 합니다.")

    queue_path = Path(a.queue)
    if not queue_path.exists():
        raise FileNotFoundError(f"대기열 파일을 찾을 수 없습니다: {queue_path}")
    with queue_path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    out = collect.OUT
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / "batch_state.json"
    state = load_state(state_path)

    attempted = 0
    skipped = 0
    duplicates = 0
    invalid = 0
    missing_links = 0
    outcomes = {}
    deploy_slugs = set()
    seen_ids = set()
    ready = []

    for index, raw in enumerate(rows, start=2):
        url = (raw.get("expedia_url") or "").strip()
        match = HOTEL_URL_RE.search(url)
        csv_id = (raw.get("expedia_id") or "").strip()
        url_id = match.group(2) if match else ""
        if not match or not url_id or (csv_id and csv_id != url_id):
            invalid += 1
            print(f"[행 {index}] Expedia 숙소 링크와 ID가 올바르지 않거나 서로 다릅니다: {url or '(링크 없음)'}")
            continue
        affiliate_url = (raw.get("affiliate_url") or "").strip()
        if not is_affiliate_url(affiliate_url):
            missing_links += 1
            print(f"[행 {index}] Creator 추적 링크가 없어 건너뜁니다.")
            continue
        hotel_id = url_id
        if hotel_id in seen_ids:
            duplicates += 1
            continue
        seen_ids.add(hotel_id)
        ready.append({
            "expedia_id": hotel_id,
            "name": (raw.get("name") or match.group(1).replace("-", " ")).strip(),
            "expedia_url": url,
            "affiliate_url": affiliate_url,
        })

    print(f"대상 {len(rows)}행 / 제휴 링크 확인 {len(ready)}곳 / 링크 없음 {missing_links}곳 / 중복 {duplicates}곳 / 잘못된 행 {invalid}개")

    with sync_playwright() as p:
        ctx = collect.open_ctx(p, a.headless)
        try:
            for row in ready:
                if attempted >= a.max_hotels:
                    break
                hotel_id = row["expedia_id"]
                previous = state.get(hotel_id)
                if not isinstance(previous, dict):
                    previous = {}
                if not a.force and is_fresh(previous, row, a):
                    skipped += 1
                    outcomes["already_complete"] = outcomes.get("already_complete", 0) + 1
                    continue

                try:
                    attempt = int(previous.get("attempt", 0) or 0) + 1
                except (TypeError, ValueError):
                    attempt = 1
                started_at = now_iso()
                state[hotel_id] = {
                    "status": "collecting",
                    "expedia_url": row["expedia_url"],
                    "affiliate_url": row["affiliate_url"],
                    "attempt": attempt,
                    "started_at": started_at,
                    "updated_at": started_at,
                    "stages": {"collection": {"status": "running", "ok": False}},
                }
                save_state(state_path, state)

                print(f"\n=== [{attempted + 1}/{a.max_hotels}] {row['name']} (Expedia ID: {hotel_id}) ===")
                page = ctx.new_page()
                result = None
                try:
                    result = collect.collect_one(
                        page,
                        row["expedia_url"],
                        a,
                        affiliate_url=row["affiliate_url"] or None,
                    )
                    if is_publishable_result(result) and (result.get("info") or {}).get("slug"):
                        deploy_slugs.add(result["info"]["slug"])
                    finished_at = now_iso()
                    record = state_from_result(row, result, attempt, started_at, finished_at, a)
                    state[hotel_id] = record
                    outcomes[record["status"]] = outcomes.get(record["status"], 0) + 1
                    stage_summary = {k: v.get("status") for k, v in record["stages"].items()}
                    print(f"배치 상태: {record['status']} | 단계: {stage_summary}")
                except Exception as exc:
                    finished_at = now_iso()
                    state[hotel_id] = {
                        "status": "failed",
                        "expedia_url": row["expedia_url"],
                        "affiliate_url": row["affiliate_url"],
                        "attempt": attempt,
                        "started_at": started_at,
                        "updated_at": finished_at,
                        "error": str(exc)[:500],
                        "stages": {
                            "collection": {"status": "failed", "ok": False, "error": str(exc)[:300]},
                        },
                    }
                    outcomes["failed"] = outcomes.get("failed", 0) + 1
                    print("오류:", exc)
                finally:
                    page.close()

                save_state(state_path, state)
                attempted += 1
                if a.sleep and attempted < a.max_hotels and row is not ready[-1]:
                    time.sleep(random.uniform(a.sleep * 0.5, a.sleep * 1.5))
        finally:
            ctx.close()

    print(f"\n이번 실행: 실제 처리 {attempted}곳 / 최근 완료로 건너뜀 {skipped}곳")
    print("결과:", outcomes or "처리 없음")
    print(f"잘못된 행 {invalid}개 / 중복 행 {duplicates}개")
    print(f"상태 파일: {state_path}")
    if deploy_slugs and not a.dry_run and not a.no_site_data:
        from git_deploy import deploy_generated
        deploy_generated(deploy_slugs)


if __name__ == "__main__":
    main()
