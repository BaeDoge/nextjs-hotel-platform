"""Supabase admin_jobs 대기열을 처리하는 로컬 Python worker."""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from supabase_client import create_supabase_client

PIPELINE_DIR = Path(__file__).resolve().parent


def make_client():
    load_dotenv(PIPELINE_DIR / ".env")
    url = (os.getenv("SUPABASE_URL") or "").strip()
    key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_KEY") or "").strip()
    if not url or not key:
        raise RuntimeError("pipeline/.env에 SUPABASE_URL과 서버 전용 SUPABASE_SECRET_KEY를 설정하세요.")
    if not key.startswith("sb_secret_"):
        try:
            part = key.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        except Exception as exc:
            raise RuntimeError("SUPABASE_SECRET_KEY 형식을 확인하지 못했습니다.") from exc
        if claims.get("role") != "service_role":
            raise RuntimeError("worker에는 sb_secret_ 또는 service_role 권한 키가 필요합니다.")
    return create_supabase_client(url, key)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def process_one(client) -> bool:
    rows = client.table("admin_jobs").select("*").eq("status", "pending").order("created_at").limit(1).execute().data or []
    if not rows:
        return False
    job = rows[0]
    claimed = client.table("admin_jobs").update({
        "status": "processing", "started_at": now_iso(), "message": "로컬 worker가 작업을 시작했습니다.",
    }).eq("id", job["id"]).eq("status", "pending").select("id").execute().data or []
    if not claimed:
        return True

    try:
        if job.get("job_type") != "refresh_hotel":
            raise RuntimeError("지원하지 않는 작업 유형입니다: " + str(job.get("job_type")))
        slug = str(job.get("target_slug") or "").strip()
        if not slug or not all(ch.isalnum() or ch == "-" for ch in slug):
            raise RuntimeError("작업의 호텔 slug가 올바르지 않습니다.")
        source_file = PIPELINE_DIR.parent / "data" / "hotels" / (slug + ".json")
        if not source_file.is_file():
            raise RuntimeError("로컬 data/hotels에 원본 JSON이 없습니다. 이 호텔은 현재 로컬 수집 데이터와 연결되지 않아 갱신할 수 없습니다.")
        source = json.loads(source_file.read_text(encoding="utf-8"))
        if not source.get("affiliate_url"):
            raise RuntimeError("로컬 호텔 JSON에 affiliate_url이 없어 갱신할 수 없습니다.")
        previous_mtime = source_file.stat().st_mtime_ns

        command = [
            sys.executable, str(PIPELINE_DIR / "refresh.py"),
            "--slug", slug, "--older-than", "-1", "--max-hotels", "1", "--sleep", "0",
        ]
        print("작업 실행:", slug)
        result = subprocess.run(command, cwd=PIPELINE_DIR, check=False)
        if result.returncode != 0:
            raise RuntimeError("호텔 갱신 프로세스가 종료 코드 " + str(result.returncode) + "를 반환했습니다.")
        if not source_file.is_file() or source_file.stat().st_mtime_ns <= previous_mtime:
            raise RuntimeError("갱신 명령은 종료됐지만 로컬 호텔 JSON이 갱신되지 않았습니다. 수집 로그를 확인하세요.")
        client.table("admin_jobs").update({
            "status": "completed", "finished_at": now_iso(), "message": "호텔 데이터 갱신 명령이 정상 종료되었습니다.",
        }).eq("id", job["id"]).execute()
        print("작업 완료:", slug)
    except Exception as exc:
        client.table("admin_jobs").update({
            "status": "failed", "finished_at": now_iso(), "message": str(exc)[:500],
        }).eq("id", job["id"]).execute()
        print("작업 실패:", str(exc)[:500])
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Stay-at 관리자 작업 worker")
    parser.add_argument("--once", action="store_true", help="대기 작업 한 건만 처리하고 종료")
    parser.add_argument("--poll-seconds", type=float, default=15, help="대기열 확인 간격(초)")
    args = parser.parse_args()
    client = make_client()
    print("Stay-at worker 시작. 종료하려면 Ctrl+C를 누르세요.")
    try:
        while True:
            processed = process_one(client)
            if args.once:
                return 0
            if not processed:
                time.sleep(max(3, args.poll_seconds))
    except KeyboardInterrupt:
        print("\nworker를 종료합니다.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
