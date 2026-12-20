"""Stable hotel identity resolution across repeated city and single-link collections."""
from __future__ import annotations

import json
import math
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any


class HotelIdentityCheckError(RuntimeError):
    """A hotel identity check could not be completed safely."""


class HotelIdentityConflictError(HotelIdentityCheckError):
    """A slug/physical property already belongs to a different Expedia listing."""


def _read_record(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    info = payload.get("info") if isinstance(payload.get("info"), dict) else {}
    return {
        "expedia_id": str(payload.get("expedia_id") or info.get("expedia_id") or "").strip(),
        "slug": str(info.get("slug") or payload.get("slug") or path.stem).strip(),
        "name": str(payload.get("name_en") or info.get("name") or "").strip(),
        "lat": payload.get("lat"),
        "lng": payload.get("lng"),
        "lat_lng": info.get("lat_lng"),
    }


def _normal_name(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9가-힣]+", (value or "").casefold()))


def _coords(record: dict[str, Any]) -> tuple[float, float] | None:
    value = record.get("lat_lng")
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        raw_lat, raw_lng = value[0], value[1]
    else:
        raw_lat, raw_lng = record.get("lat"), record.get("lng")
    try:
        lat, lng = float(raw_lat), float(raw_lng)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


def _distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1 = map(math.radians, a)
    lat2, lng2 = map(math.radians, b)
    dlat, dlng = lat2 - lat1, lng2 - lng1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(h))


def _same_physical_property(current: dict[str, Any], existing: dict[str, Any]) -> bool:
    current_name = _normal_name(str(current.get("name") or ""))
    existing_name = _normal_name(str(existing.get("name") or ""))
    current_coords, existing_coords = _coords(current), _coords(existing)
    if not current_name or not existing_name or not current_coords or not existing_coords:
        return False
    if _distance_km(current_coords, existing_coords) > 0.3:
        return False

    current_tokens, existing_tokens = set(current_name.split()), set(existing_name.split())
    overlap = len(current_tokens & existing_tokens) / max(1, min(len(current_tokens), len(existing_tokens)))
    similarity = SequenceMatcher(None, current_name, existing_name).ratio()
    return overlap >= 0.85 or similarity >= 0.92


def _check_record_conflict(
    current: dict[str, Any],
    existing: dict[str, Any],
    *,
    wanted_id: str,
    wanted_slug: str,
) -> None:
    existing_id = str(existing.get("expedia_id") or "").strip()
    existing_slug = str(existing.get("slug") or "").strip()
    if existing_slug == wanted_slug:
        if existing_id and existing_id != wanted_id:
            raise HotelIdentityConflictError(
                f"slug '{wanted_slug}'는 이미 다른 Expedia ID {existing_id}에 연결되어 있습니다."
            )
        if not existing_id:
            same_name = (
                _normal_name(str(current.get("name") or ""))
                == _normal_name(str(existing.get("name") or ""))
            )
            current_coords, existing_coords = _coords(current), _coords(existing)
            location_known = bool(current_coords and existing_coords)
            same_property = _same_physical_property(current, existing)
            if not same_property and not (same_name and not location_known):
                raise HotelIdentityConflictError(
                    f"기존 slug '{wanted_slug}'에는 Expedia ID가 아직 기록되지 않았고 "
                    "이름·좌표도 동일 숙소로 확인되지 않습니다. 기존 행을 덮어쓰지 않습니다."
                )
        # A legacy row with the same verified slug is reused and receives its ID on upsert.
        return
    if existing_id != wanted_id and _same_physical_property(current, existing):
        raise HotelIdentityConflictError(
            f"Expedia ID {wanted_id}가 기존 숙소 '{existing_slug}' "
            f"(Expedia ID {existing_id or '미기록'})와 이름·좌표가 유사합니다. "
            "다른 Expedia listing인지 동일 숙소의 중복 listing인지 확인이 필요합니다."
        )


def find_local_canonical_slug(
    current: dict[str, Any],
    proposed_slug: str,
    *,
    output_dir: Path,
    site_dir: Path,
) -> str | None:
    """Find an earlier local record, preferring site JSON over raw pipeline JSON."""
    wanted_id = str(current.get("expedia_id") or "").strip()
    wanted_slug = str(proposed_slug).strip()
    if not wanted_id:
        return None

    canonical: str | None = None
    for directory in (site_dir, output_dir):
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            existing = _read_record(path)
            if not existing:
                continue
            _check_record_conflict(
                current, existing, wanted_id=wanted_id, wanted_slug=wanted_slug
            )
            if existing.get("expedia_id") == wanted_id and canonical is None:
                canonical = existing.get("slug") or path.stem
    return canonical


def _first_row(query: Any) -> dict[str, Any] | None:
    result = query.limit(1).execute()
    data = getattr(result, "data", None) or []
    return data[0] if data else None


def resolve_existing_slug(
    current: dict[str, Any],
    proposed_slug: str,
    *,
    output_dir: Path,
    site_dir: Path,
    supabase: Any = None,
) -> str:
    """Resolve one stable slug using local history and, optionally, Supabase.

    Exact Expedia IDs are protected by a database unique index. Different IDs with
    nearly identical names and coordinates are blocked for manual review rather
    than silently merged.
    """
    wanted_id = str(current.get("expedia_id") or "").strip()
    wanted_slug = str(proposed_slug).strip()
    if not wanted_id or not wanted_slug:
        raise ValueError("Expedia ID와 숙소 slug가 필요합니다.")

    local_slug = find_local_canonical_slug(
        current,
        wanted_slug,
        output_dir=output_dir,
        site_dir=site_dir,
    )
    candidate_slugs = list(dict.fromkeys(
        slug for slug in (local_slug, wanted_slug) if slug
    ))

    if supabase is not None:
        table = supabase.table("hotels")
        by_id = _first_row(
            table.select("id, slug, expedia_id, name_en, lat, lng").eq("expedia_id", wanted_id)
        )
        if by_id:
            db_slug = str(by_id.get("slug") or "").strip()
            if db_slug:
                return db_slug

        existing_rows = (
            table.select("id, slug, expedia_id, name_en, lat, lng").execute().data or []
        )
        for row in existing_rows:
            if not isinstance(row, dict):
                continue
            existing = {
                "expedia_id": row.get("expedia_id"),
                "slug": row.get("slug"),
                "name": row.get("name_en"),
                "lat": row.get("lat"),
                "lng": row.get("lng"),
            }
            _check_record_conflict(
                current, existing, wanted_id=wanted_id, wanted_slug=wanted_slug
            )

        for candidate_slug in candidate_slugs:
            by_slug = _first_row(
                table.select("id, slug, expedia_id, name_en, lat, lng").eq("slug", candidate_slug)
            )
            if not by_slug:
                continue
            existing_id = str(by_slug.get("expedia_id") or "").strip()
            if existing_id and existing_id != wanted_id:
                _check_record_conflict(
                    current,
                    {
                        "expedia_id": existing_id,
                        "slug": by_slug.get("slug"),
                        "name": by_slug.get("name_en"),
                        "lat": by_slug.get("lat"),
                        "lng": by_slug.get("lng"),
                    },
                    wanted_id=wanted_id,
                    wanted_slug=candidate_slug,
                )
                raise HotelIdentityConflictError(
                    f"slug '{candidate_slug}'는 Expedia ID {existing_id}가 사용 중입니다."
                )
            db_slug = str(by_slug.get("slug") or "").strip()
            if db_slug:
                return db_slug

    return local_slug or wanted_slug
