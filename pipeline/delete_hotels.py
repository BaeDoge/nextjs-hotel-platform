"""등록된 숙소를 사이트 데이터, Supabase 및 로컬 산출물에서 안전하게 삭제한다."""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from supabase import create_client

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
    key = (os.getenv("SUPABASE_SERVICE_KEY") or "").strip()
    if not url and not key:
        return None
    if not url or not key:
        raise RuntimeError(
            "pipeline/.env에 SUPABASE_URL과 SUPABASE_SERVICE_KEY를 모두 설정해야 합니다. "
            "DB 삭제 여부를 확인할 수 없어 작업을 중단했습니다."
        )
    if key.startswith("sb_publishable_"):
        raise RuntimeError("SUPABASE_SERVICE_KEY에 publishable 키가 들어 있습니다. service_role/Secret 키를 사용하세요.")
    return create_client(url, key)


def fetch_remote_hotels(client) -> list[dict[str, Any]]:
    if client is None:
        return []
    result = (
        client.table("hotels")
        .select("id,slug,name_ko,name_en,area,region,published")
        .order("name_en")
        .execute()
    )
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

        kept = []
        for row in rows:
            row_slug = (row.get("expedia_url") or "").lower()
            same_slug = f"/{slug.lower()}.h" in row_slug
            same_id = bool(expedia_id and (row.get("expedia_id") or "").strip() == expedia_id)
            if same_slug or same_id:
                removed += 1
            else:
                kept.append(row)
        if len(kept) == len(rows):
            continue

        temp = path.with_name(path.name + ".tmp")
        with temp.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(kept)
        temp.replace(path)
    return removed


def _remove_batch_state(slug: str, expedia_id: str | None) -> bool:
    if not BATCH_STATE.exists():
        return False
    state = _read_json(BATCH_STATE)
    if state is None:
        raise RuntimeError(f"수집 상태 파일을 읽지 못해 삭제할 수 없습니다: {BATCH_STATE}")

    removed = False
    for key, record in list(state.items()):
        if not isinstance(record, dict):
            continue
        same_slug = str(record.get("hotel_slug") or "").lower() == slug.lower()
        same_id = bool(expedia_id and str(key) == expedia_id)
        same_url_id = bool(expedia_id and _expedia_id_from_url(record.get("expedia_url")) == expedia_id)
        if same_slug or same_id or same_url_id:
            del state[key]
            removed = True
    if removed:
        temp = BATCH_STATE.with_name(BATCH_STATE.name + ".tmp")
        temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(BATCH_STATE)
    return removed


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
    backup_manifest["deleted_files"] = deleted_files
    backup_manifest["removed_queue_rows"] = queue_rows
    backup_manifest["removed_batch_state"] = state_removed
    backup_manifest["supabase_deleted"] = remote_deleted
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
        "backup_dir": str(backup_dir),
    }


def _display_record(record: HotelRecord) -> str:
    source = " + ".join(sorted(record.sources)) or "알 수 없음"
    visibility = "공개" if record.published is True else "미공개" if record.published is False else "로컬"
    region = record.region or "지역 미상"
    return f"{record.name_ko or record.name_en} ({record.name_en}) | {region} | {visibility} | {source}"


def run_interactive() -> int:
    client = load_supabase()
    local = list_local_hotels()
    remote = fetch_remote_hotels(client)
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
        except Exception as exc:
            failures += 1
            print(f"삭제 실패: {exc}")

    print(f"\n삭제 완료 {len(selected) - failures}/{len(selected)}곳")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run_interactive())
