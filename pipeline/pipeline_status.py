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


def publication_allowed(review_quality: dict[str, Any] | None) -> bool:
    """Publish only when the cross-platform review quality gate explicitly passes."""
    return isinstance(review_quality, dict) and review_quality.get("passed") is True


def deployment_allowed(result: dict[str, Any]) -> bool:
    """Git deployment is allowed only after a successful Supabase upload."""
    if not result or result.get("_quarantined"):
        return False
    pipeline = result.get("_pipeline") or {}
    upload = pipeline.get("supabase_upload") or {}
    return upload.get("ok") is True


def upload_error_guidance(error: BaseException) -> str:
    """Append the exact migration/cache guidance for PostgREST missing-column errors."""
    message = str(error)
    upper = message.upper()
    if "PGRST204" in upper:
        if "REVIEW_QUALITY" in upper or "EXPEDIA_ID" in upper:
            message += (
                "\n  → 이 저장소에는 해당 DB 컬럼을 추가하는 "
                "supabase/migrations/0010_review_quality_expedia_identity.sql 마이그레이션이 있습니다. "
                "Supabase Dashboard > SQL Editor에서 해당 파일 전체를 실행하세요. "
                "이 SQL은 review_quality, expedia_id 컬럼과 Expedia ID UNIQUE 인덱스를 추가하고 "
                "PostgREST 스키마 캐시를 갱신합니다."
            )
        else:
            message += (
                "\n  → Supabase Dashboard > SQL Editor에서 "
                "supabase/migrations/0006_facts.sql, 0007_analysis_geo.sql, "
                "0008_regions.sql에 해당하는 컬럼 마이그레이션을 실행하세요. "
                "컬럼이 이미 존재한다면 NOTIFY pgrst, 'reload schema'로 "
                "PostgREST 스키마 캐시를 갱신하세요."
            )
        message += " 자세한 내용은 README.ko.md의 Supabase 컬럼 오류(PGRST204)를 참고하세요."
    return message
