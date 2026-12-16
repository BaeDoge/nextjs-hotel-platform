"""Helpers for reporting collection and persistence outcomes."""
from __future__ import annotations

from typing import Any


def collection_exit_code(result: dict[str, Any], *, dry_run: bool = False) -> int:
    """Return non-zero when a requested Supabase upload did not complete.

    Missing Supabase configuration intentionally remains a local-only success;
    explicit dry runs also succeed without attempting an upload.
    """
    if dry_run:
        return 0
    pipeline = result.get("_pipeline") or {}
    upload = pipeline.get("supabase_upload") or {}
    status = upload.get("status")
    return 0 if status in {"uploaded", "not_configured"} else 1


def upload_error_guidance(error: BaseException) -> str:
    """Append migration/cache guidance for PostgREST missing-column errors."""
    message = str(error)
    if "PGRST204" in message.upper():
        message += (
            "\n  → Supabase Dashboard > SQL Editor에서 "
            "supabase/migrations/0006_facts.sql, 0007_analysis_geo.sql, "
            "0008_regions.sql에 해당하는 컬럼 마이그레이션을 실행하세요. "
            "컬럼이 이미 존재한다면 NOTIFY pgrst, 'reload schema'로 "
            "PostgREST 스키마 캐시를 갱신하세요. 자세한 SQL은 README.ko.md의 "
            "Supabase 컬럼 오류(PGRST204) 항목을 참고하세요."
        )
    return message
