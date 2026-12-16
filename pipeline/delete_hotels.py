"""등록된 숙소를 사이트 데이터, Supabase 및 로컬 산출물에서 안전하게 삭제한다."""
from __future__ import annotations

import base64
import csv
import json
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from supabase_client import (
    certificate_error_guidance,
    create_supabase_client,
    is_certificate_verification_error,
)

PIPELINE_DIR = Path(__file__).resolve().parent
ROOT_DIR = PIPELINE_DIR.parent
LOCAL_DATA_DIR = ROOT_DIR / "data" / "hotels"
RAW_DATA_DIR = PIPELINE_DIR / "out"
IMAGE_DIR = ROOT_DIR / "public" / "hotels"
QUEUE_DIR = RAW_DATA_DIR / "queues"
BATCH_STATE = RAW_DATA_DIR / "batch_state.json"
BACKUP_ROOT = RAW_DATA_DIR / "deleted_hotels"
CHILD_TABLES = ("platform_ratings", "nationality_stats", "price_snapshots")
SAFE_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,180}$", re.I)
HOTEL_ID_RE = re.compile(r"\.h(\d+)\.Hotel-Information", re.I)


@dataclass
class HotelRecord:
    slug: str
    name_en: str
    name_ko: str = ""
    region: str = ""
    published: bool | None = None
    sources: set[str] = field(default_factory=set)
    db_id: str | None = None
    expedia_id: str | None = None
    country_code: str | None = None
    region_slug: str | None = None


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _expedia_id_from_url(value: str | None) -> str | None:
    match = HOTEL_ID_RE.search(value or "")
    return match.group(1) if match else None


def list_local_hotels(directory: Path = LOCAL_DATA_DIR) -> dict[str, HotelRecord]:
    """웹사이트용 JSON 파일을 slug 기준으로 정리한다."""
    records: dict[str, HotelRecord] = {}
    if not directory.exists():
        return records

    for path in sorted(directory.glob("*.json")):
        data = _read_json(path)
        if not data:
            continue
        slug = str(data.get("slug") or path.stem).strip()
        if not SAFE_SLUG.fullmatch(slug):
            continue
        record = records.get(slug) or HotelRecord(slug=slug, name_en=slug)
        record.name_en = str(data.get("name_en") or record.name_en)
        record.name_ko = str(data.get("name_ko") or record.name_ko)
        record.region = str(data.get("region") or data.get("area") or record.region)
        record.country_code = str(data.get("country_code") or record.country_code or "") or None
        record.region_slug = str(data.get("region_slug") or record.region_slug or "") or None
        record.sources.add("로컬 JSON")
        info = data.get("info") if isinstance(data.get("info"), dict) else {}
        record.expedia_id = str(info.get("expedia_id") or record.expedia_id or "")
        if not record.expedia_id:
            record.expedia_id = _expedia_id_from_url(str(data.get("affiliate_url") or ""))
        records[slug] = record
    return records


def merge_hotel_records(
    local: dict[str, HotelRecord],
    remote_rows: list[dict[str, Any]],
) -> list[HotelRecord]:
    """로컬 JSON과 Supabase 숙소를 slug 기준으로 합친다."""
    merged = {slug: record for slug, record in local.items()}
    for row in remote_rows:
        slug = str(row.get("slug") or "").strip()
        if not SAFE_SLUG.fullmatch(slug):
            continue
        record = merged.get(slug) or HotelRecord(slug=slug, name_en=slug)
        record.name_en = str(row.get("name_en") or record.name_en)
        record.name_ko = str(row.get("name_ko") or record.name_ko)
        record.region = str(row.get("region") or row.get("area") or record.region)
        record.country_code = str(row.get("country_code") or record.country_code or "") or None
        record.region_slug = str(row.get("region_slug") or record.region_slug or "") or None
        record.db_id = str(row.get("id") or "") or None
        record.published = row.get("published")
        record.sources.add("Supabase")
        merged[slug] = record
    return sorted(merged.values(), key=lambda item: (item.region, item.name_ko or item.name_en))


def load_supabase():
    """Supabase가 설정됐다면 service-role/secret으로 연결한다.

    URL만 있거나 읽기 전용 키만 들어간 경우, DB 삭제를 건너뛴 채
    로컬만 삭제하는 사고를 막기 위해 작업을 중단한다.
    """
    load_dotenv(PIPELINE_DIR / ".env")
    url = (os.getenv("SUPABASE_URL") or "").strip()
    key = (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_KEY") or "").strip()
    if not url and not key:
        return None
    if not url or not key:
        raise RuntimeError(
            "pipeline/.env에 SUPABASE_URL과 SUPABASE_SECRET_KEY를 설정해야 합니다. (이전 SUPABASE_SERVICE_KEY 변수도 지원합니다.) "
            "DB 삭제 여부를 확인할 수 없어 작업을 중단했습니다."
        )
    if key.startswith("sb_secret_"):
        return create_supabase_client(url, key)
    if key.startswith("sb_publishable_"):
        raise RuntimeError("현재 Supabase 키가 publishable 키입니다. pipeline/.env의 SUPABASE_SECRET_KEY에 sb_secret_ 키를 넣으세요. 이전 SUPABASE_SERVICE_KEY도 지원하지만 SUPABASE_SECRET_KEY가 우선합니다. .env에 Secret이 있는데도 오류가 나면 Windows 사용자/시스템 환경 변수의 SUPABASE_SECRET_KEY가 .env보다 우선 적용되는지 확인하세요.")
    parts = key.split(".")
    if len(parts) != 3:
        raise RuntimeError("SUPABASE_SECRET_KEY가 service_role JWT 또는 sb_secret_ 형식인지 확인하세요.")
    try:
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
    except (ValueError, json.JSONDecodeError, UnicodeError) as exc:
        raise RuntimeError("SUPABASE_SECRET_KEY의 권한을 확인하지 못했습니다.") from exc
    if claims.get("role") != "service_role":
        raise RuntimeError("SUPABASE_SECRET_KEY가 service_role 키가 아닙니다. publishable/anon 키로는 DB 삭제를 진행할 수 없습니다.")
    return create_supabase_client(url, key)


def fetch_remote_hotels(client) -> list[dict[str, Any]]:
    if client is None:
        return []
    try:
        result = (
            client.table("hotels")
            .select("id,slug,name_ko,name_en,area,region,country_code,region_slug,published")
            .order("name_en")
            .execute()
        )
    except Exception as exc:
        if is_certificate_verification_error(exc):
            raise RuntimeError(certificate_error_guidance()) from exc
        raise
    return result.data or []


def _safe_child(parent: Path, child_name: str) -> Path:
    if not SAFE_SLUG.fullmatch(child_name):
        raise ValueError(f"안전하지 않은 숙소 slug입니다: {child_name!r}")
    candidate = parent / child_name
    # Resolve and assert the generated path remains a direct child.
    if candidate.resolve().parent != parent.resolve():
        raise ValueError(f"삭제 경로가 허용된 폴더 밖을 가리킵니다: {candidate}")
    return candidate


def _backup_path(slug: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = _safe_child(BACKUP_ROOT, slug) / stamp
    destination.mkdir(parents=True, exist_ok=False)
    return destination


def _copy_if_present(source: Path, destination: Path) -> bool:
    if not source.exists():
        return False
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return True


def filter_queue_rows(
    rows: list[dict[str, Any]], slug: str, expedia_id: str | None
) -> tuple[list[dict[str, Any]], int]:
    """숙소 slug 또는 Expedia ID가 정확히 일치하는 대기열 행만 제거한다."""
    kept = []
    removed = 0
    for row in rows:
        row_slug = (row.get("expedia_url") or "").lower()
        same_slug = f"/{slug.lower()}.h" in row_slug
        same_id = bool(expedia_id and (row.get("expedia_id") or "").strip() == expedia_id)
        if same_slug or same_id:
            removed += 1
        else:
            kept.append(row)
    return kept, removed


def _remove_queue_rows(slug: str, expedia_id: str | None) -> int:
    removed = 0
    if not QUEUE_DIR.exists():
        return removed
    for path in QUEUE_DIR.glob("*.csv"):
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)
                fieldnames = reader.fieldnames
                if not fieldnames:
                    continue
                rows = list(reader)
        except (OSError, csv.Error):
            continue

        kept, removed_count = filter_queue_rows(rows, slug, expedia_id)
        removed += removed_count
        if not removed_count:
            continue

        temp = path.with_name(path.name + ".tmp")
        with temp.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(kept)
        temp.replace(path)
    return removed


def filter_batch_state(state: dict[str, Any], slug: str, expedia_id: str | None) -> tuple[dict[str, Any], bool]:
    """숙소 slug 또는 Expedia ID에 해당하는 배치 이력만 제거한다."""
    updated = dict(state)
    removed = False
    for key, record in list(updated.items()):
        if not isinstance(record, dict):
            continue
        same_slug = str(record.get("hotel_slug") or "").lower() == slug.lower()
        same_id = bool(expedia_id and str(key) == expedia_id)
        same_url_id = bool(expedia_id and _expedia_id_from_url(record.get("expedia_url")) == expedia_id)
        if same_slug or same_id or same_url_id:
            del updated[key]
            removed = True
    return updated, removed


def _remove_batch_state(slug: str, expedia_id: str | None) -> bool:
    if not BATCH_STATE.exists():
        return False
    state = _read_json(BATCH_STATE)
    if state is None:
        raise RuntimeError(f"수집 상태 파일을 읽지 못해 삭제할 수 없습니다: {BATCH_STATE}")

    updated, removed = filter_batch_state(state, slug, expedia_id)
    if removed:
        temp = BATCH_STATE.with_name(BATCH_STATE.name + ".tmp")
        temp.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(BATCH_STATE)
    return removed


def _site_ssl_verification_enabled() -> bool:
    """캐시 재검증 HTTPS 인증서 검증 여부를 반환한다(기본값: true)."""
    value = (os.getenv("SITE_SSL_VERIFY") or "true").strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError("SITE_SSL_VERIFY 값은 true 또는 false로 설정하세요.")


def _revalidate_site(record: HotelRecord) -> bool | None:
    """배포된 목록/지역/숙소 페이지 캐시를 갱신한다. 미설정이면 None."""
    import ssl
    import urllib.error
    import urllib.parse
    import urllib.request

    site = (os.getenv("SITE_URL") or "").strip()
    secret = (os.getenv("REVALIDATE_SECRET") or "").strip()
    if not site and not secret:
        return None
    if not site or not secret:
        print("  SITE_URL/REVALIDATE_SECRET 설정이 불완전해 배포 캐시 갱신을 건너뜁니다.")
        return False

    try:
        verify_ssl = _site_ssl_verification_enabled()
    except ValueError as exc:
        print(f"  캐시 갱신 설정 오류: {exc} 캐시 갱신을 건너뜁니다.")
        return False

    ssl_context = ssl.create_default_context()
    if not verify_ssl:
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        print(
            "  주의: SITE_SSL_VERIFY=false — Vercel 캐시 갱신 요청의 HTTPS "
            "인증서 검증을 비활성화했습니다. 신뢰할 수 있는 사내 네트워크에서만 사용하세요."
        )

    paths = {"/", f"/hotels/{record.slug}", "/sitemap.xml"}
    country_code = record.country_code
    region_slug = record.region_slug
    # 구버전 데이터는 지역 정보가 area만 있고 country/slug가 없는 경우가
    # 있다. 사이트의 동일 기본값(jp/오사카)을 캐시 무효화에도 적용한다.
    if record.region == "오사카":
        country_code = country_code or "jp"
        region_slug = region_slug or "osaka"
    if country_code and region_slug:
        paths.add(f"/{country_code.lower()}/{region_slug}")
    success = True
    for path in sorted(paths):
        url = (
            f"{site.rstrip('/')}/api/revalidate?"
            f"path={urllib.parse.quote(path, safe='/')}"
        )
        request = urllib.request.Request(
            url,
            method="POST",
            headers={"X-Revalidate-Secret": secret},
        )
        try:
            with urllib.request.urlopen(request, timeout=20, context=ssl_context) as response:
                success = success and 200 <= response.status < 300
        except (OSError, urllib.error.URLError) as exc:
            print(f"  캐시 갱신 실패 ({path}): {str(exc)[:180]}")
            success = False
    return success

def _fetch_remote_snapshot(client, slug: str) -> dict[str, Any] | None:
    rows = client.table("hotels").select("*").eq("slug", slug).limit(2).execute().data or []
    if len(rows) > 1:
        raise RuntimeError(f"Supabase에서 동일 slug의 숙소가 여러 건 조회됐습니다: {slug}")
    if not rows:
        return None
    hotel = rows[0]
    hotel_id = hotel["id"]
    snapshot: dict[str, Any] = {"hotel": hotel, "children": {}}
    for table in CHILD_TABLES:
        snapshot["children"][table] = (
            client.table(table).select("*").eq("hotel_id", hotel_id).execute().data or []
        )
    return snapshot


def delete_hotel(record: HotelRecord, client=None, *, allow_local_only: bool = False) -> dict[str, Any]:
    """DB 부모 row를 먼저 삭제해 FK cascade를 실행한 뒤 로컬 산출물을 제거한다."""
    slug = record.slug
    raw_record = _read_json(RAW_DATA_DIR / f"{slug}.json") or {}
    raw_info = raw_record.get("info") if isinstance(raw_record.get("info"), dict) else {}
    if not record.expedia_id:
        record.expedia_id = str(raw_info.get("expedia_id") or "") or None
    if not SAFE_SLUG.fullmatch(slug):
        raise ValueError(f"안전하지 않은 숙소 slug입니다: {slug!r}")

    db_snapshot = _fetch_remote_snapshot(client, slug) if client is not None else None
    if client is None and not allow_local_only:
        raise RuntimeError("Supabase가 연결되지 않았습니다. 로컬 전용 삭제를 명시적으로 승인해야 합니다.")

    backup_dir = _backup_path(slug)
    backup_manifest: dict[str, Any] = {
        "slug": slug,
        "name_en": record.name_en,
        "name_ko": record.name_ko,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "supabase": db_snapshot,
        "local_files": {},
    }

    sources = (
        (LOCAL_DATA_DIR / f"{slug}.json", backup_dir / "data" / f"{slug}.json"),
        (RAW_DATA_DIR / f"{slug}.json", backup_dir / "pipeline_out" / f"{slug}.json"),
        (_safe_child(IMAGE_DIR, slug), backup_dir / "images" / slug),
    )
    for source, destination in sources:
        backup_manifest["local_files"][str(source.relative_to(ROOT_DIR))] = _copy_if_present(source, destination)

    # Persist recovery information before deleting the database record.
    manifest_path = backup_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(backup_manifest, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    remote_deleted = False
    if client is not None and db_snapshot:
        hotel_id = db_snapshot["hotel"]["id"]
        deleted = (
            client.table("hotels")
            .delete()
            .eq("id", hotel_id)
            .select("id,slug")
            .execute()
            .data
            or []
        )
        if not deleted:
            raise RuntimeError("Supabase 숙소 삭제 결과를 확인하지 못했습니다. 로컬 데이터는 보존했습니다.")
        remote_deleted = True

    deleted_files: list[str] = []
    for source, _destination in sources:
        if source.is_dir():
            shutil.rmtree(source)
            deleted_files.append(str(source.relative_to(ROOT_DIR)))
        elif source.is_file():
            source.unlink()
            deleted_files.append(str(source.relative_to(ROOT_DIR)))

    queue_rows = _remove_queue_rows(slug, record.expedia_id)
    state_removed = _remove_batch_state(slug, record.expedia_id)
    revalidated = _revalidate_site(record)
    backup_manifest["deleted_files"] = deleted_files
    backup_manifest["removed_queue_rows"] = queue_rows
    backup_manifest["removed_batch_state"] = state_removed
    backup_manifest["supabase_deleted"] = remote_deleted
    backup_manifest["site_revalidated"] = revalidated
    manifest_path.write_text(
        json.dumps(backup_manifest, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )

    return {
        "slug": slug,
        "name": record.name_ko or record.name_en,
        "supabase_deleted": remote_deleted,
        "local_files_deleted": deleted_files,
        "queue_rows_removed": queue_rows,
        "batch_state_removed": state_removed,
        "site_revalidated": revalidated,
        "backup_dir": str(backup_dir),
    }


def _display_record(record: HotelRecord) -> str:
    source = " + ".join(sorted(record.sources)) or "알 수 없음"
    visibility = "공개" if record.published is True else "미공개" if record.published is False else "로컬"
    region = record.region or "지역 미상"
    return f"{record.name_ko or record.name_en} ({record.name_en}) | {region} | {visibility} | {source}"


def run_interactive() -> int:
    try:
        client = load_supabase()
        remote = fetch_remote_hotels(client)
    except Exception as exc:
        message = certificate_error_guidance() if is_certificate_verification_error(exc) else str(exc)
        print(f"Supabase 연결 실패: {message}")
        return 1

    local = list_local_hotels()
    records = merge_hotel_records(local, remote)

    if not records:
        print("삭제할 등록 숙소가 없습니다.")
        return 0

    if client is None:
        print("주의: Supabase 접속 정보가 없어 로컬 JSON/이미지만 조회합니다.")
        print("사이트가 Supabase를 사용 중이라면 DB 레코드는 그대로 남습니다.")
        print("DB까지 삭제하려면 pipeline/.env에 service_role/Secret 키를 설정해야 합니다.\n")

    keyword = input("지역 또는 숙소명 검색 (Enter=전체 목록, 예: 오사카): ").strip().casefold()
    filtered = [
        record for record in records
        if not keyword or keyword in " ".join((record.region, record.name_ko, record.name_en, record.slug)).casefold()
    ]
    if not filtered:
        print("검색 조건에 맞는 등록 숙소가 없습니다.")
        return 0

    print("\n등록된 숙소")
    for index, record in enumerate(filtered, 1):
        print(f"  {index:>2}. {_display_record(record)}")
    raw = input("\n삭제할 숙소 번호 (여러 개는 쉼표로 구분, 취소는 0): ").strip()
    if raw in ("", "0"):
        print("삭제를 취소했습니다.")
        return 0

    try:
        selected_indexes = []
        for item in raw.split(","):
            number = int(item.strip())
            if number < 1 or number > len(filtered):
                raise ValueError
            selected_indexes.append(number - 1)
        selected_indexes = list(dict.fromkeys(selected_indexes))
    except ValueError:
        print("올바른 번호를 입력하지 않아 삭제를 취소했습니다.")
        return 2

    selected = [filtered[index] for index in selected_indexes]
    print("\n삭제 대상")
    for record in selected:
        print(f"  - {_display_record(record)}")
        print(f"    slug: {record.slug}")
    print("\n삭제 전 로컬 JSON, 원본 JSON, 이미지 폴더를 pipeline/out/deleted_hotels에 백업합니다.")
    if client is not None:
        print("Supabase 숙소와 평점/국적/가격 통계도 함께 삭제합니다.")
    else:
        print("Supabase는 삭제되지 않습니다. 로컬 파일만 삭제됩니다.")

    confirmation = input("\n위 숙소를 삭제하려면 DELETE를 입력하세요: ").strip()
    if confirmation != "DELETE":
        print("삭제를 취소했습니다.")
        return 0

    if client is None:
        local_confirmation = input("로컬 데이터만 삭제합니다. 계속하려면 LOCAL ONLY를 입력하세요: ").strip()
        if local_confirmation != "LOCAL ONLY":
            print("삭제를 취소했습니다.")
            return 0

    failures = 0
    for record in selected:
        print(f"\n삭제 중: {record.name_ko or record.name_en}")
        try:
            result = delete_hotel(record, client, allow_local_only=(client is None))
            print("삭제 완료:", result["name"])
            print("  Supabase:", "삭제" if result["supabase_deleted"] else "해당 없음/로컬 전용")
            print("  로컬 파일:", ", ".join(result["local_files_deleted"]) or "해당 없음")
            print("  백업:", result["backup_dir"])
            cache_status = result["site_revalidated"]
            if cache_status is True:
                print("  사이트 캐시: 갱신 완료")
            elif cache_status is False:
                print("  사이트 캐시: 갱신 실패 (숙소 로컬 삭제는 완료)")
            else:
                print("  사이트 캐시: 설정되지 않아 건너뜀")
        except Exception as exc:
            failures += 1
            message = certificate_error_guidance() if is_certificate_verification_error(exc) else str(exc)
            print(f"삭제 실패: {message}")

    print(f"\n삭제 완료 {len(selected) - failures}/{len(selected)}곳")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run_interactive())
