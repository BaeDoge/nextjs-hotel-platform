"""로컬 및 Supabase의 기존 호텔 정보를 백업한 뒤 초기화한다.

실행:
  cd pipeline
  uv run python reset_data.py

백업 경로: pipeline/out/reset_backups/<timestamp>/
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from site_tls import create_site_ssl_context
from supabase_client import create_supabase_client

PIPELINE_DIR = Path(__file__).resolve().parent
ROOT_DIR = PIPELINE_DIR.parent
OUT_DIR = PIPELINE_DIR / "out"
LOCAL_HOTELS = ROOT_DIR / "data" / "hotels"
PUBLIC_HOTELS = ROOT_DIR / "public" / "hotels"
CHILD_TABLES = ("platform_ratings", "nationality_stats", "price_snapshots")


def env(name: str) -> str:
    return (os.getenv(name) or "").strip()


def make_client():
    url = env("SUPABASE_URL")
    key = env("SUPABASE_SECRET_KEY") or env("SUPABASE_SERVICE_KEY")
    if not url or not key:
        raise RuntimeError("Supabase 초기화를 위해 SUPABASE_URL과 SUPABASE_SECRET_KEY가 필요합니다.")
    if key.startswith("sb_publishable_"):
        raise RuntimeError("publishable 키로는 DB를 초기화할 수 없습니다. sb_secret_ 키를 설정하세요.")
    if "." in key and not key.startswith("sb_secret_"):
        import base64
        try:
            part = key.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
        except Exception as exc:
            raise RuntimeError("Supabase 서버 키 형식을 확인하지 못했습니다.") from exc
        if claims.get("role") != "service_role":
            raise RuntimeError("SUPABASE_SECRET_KEY가 service_role 권한이 아닙니다.")
    return create_supabase_client(url, key)


def backup_database(client, archive: Path) -> list[dict]:
    """Create a complete snapshot before any remote or local deletion."""
    hotels = client.table("hotels").select("*").execute().data or []
    hotel_ids = [row["id"] for row in hotels if row.get("id")]
    snapshot = {"created_at": datetime.now(timezone.utc).isoformat(), "hotels": hotels, "children": {}}
    for table in CHILD_TABLES:
        rows = []
        for start in range(0, len(hotel_ids), 100):
            batch = hotel_ids[start:start + 100]
            if batch:
                rows.extend(client.table(table).select("*").in_("hotel_id", batch).execute().data or [])
        snapshot["children"][table] = rows

    archive.mkdir(parents=True, exist_ok=True)
    snapshot_path = archive / "supabase_snapshot.json"
    snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    if not snapshot_path.is_file() or snapshot_path.stat().st_size == 0:
        raise RuntimeError("Supabase 백업 파일을 생성하지 못했습니다.")
    print("Supabase 백업 완료:", len(hotels), "곳")
    return hotels


def backup_local(archive: Path) -> None:
    """Copy all local hotel and pipeline output files before deleting originals."""
    for source, destination in [
        (LOCAL_HOTELS, archive / "local_files" / "data" / "hotels"),
        (PUBLIC_HOTELS, archive / "local_files" / "public" / "hotels"),
    ]:
        if source.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, destination, dirs_exist_ok=True)
            if not destination.exists():
                raise RuntimeError("로컬 백업 폴더를 만들지 못했습니다: " + str(destination))
            print("로컬 백업 완료:", source.relative_to(ROOT_DIR))

    raw_backup = archive / "pipeline_out"
    raw_backup.mkdir(parents=True, exist_ok=True)
    if OUT_DIR.exists():
        for item in list(OUT_DIR.iterdir()):
            if item.name == "reset_backups":
                continue
            destination = raw_backup / item.name
            if item.is_dir():
                shutil.copytree(item, destination, dirs_exist_ok=True)
            else:
                shutil.copy2(item, destination)
    print("로컬 호텔 JSON, 이미지, 수집 이력 및 작업 데이터를 모두 복사 백업했습니다.")


def delete_database(client, hotels: list[dict]) -> None:
    hotel_ids = [row["id"] for row in hotels if row.get("id")]
    for start in range(0, len(hotel_ids), 100):
        batch = hotel_ids[start:start + 100]
        if batch:
            deleted = client.table("hotels").delete().in_("id", batch).select("id").execute().data or []
            if len(deleted) != len(batch):
                raise RuntimeError("Supabase 삭제 결과 개수가 일치하지 않습니다. 로컬 원본은 아직 유지됩니다.")
    # 이전 초기화 전에 등록된 갱신 작업은 새 데이터에 잘못 적용되지 않도록 정리한다.
    try:
        client.table("admin_jobs").delete().gte("created_at", "1970-01-01T00:00:00Z").execute()
        print("기존 관리자 작업 대기열을 비웠습니다.")
    except Exception as exc:
        print("관리자 작업 대기열 정리는 건너뜁니다:", str(exc)[:160])
    print("Supabase 호텔 초기화 완료:", len(hotel_ids), "곳")


def clear_local() -> None:
    """Remove local sources only after database and local snapshots have succeeded."""
    for source in (LOCAL_HOTELS, PUBLIC_HOTELS):
        if source.exists():
            shutil.rmtree(source)
            print("로컬 데이터 삭제:", source.relative_to(ROOT_DIR))
    if OUT_DIR.exists():
        for item in list(OUT_DIR.iterdir()):
            if item.name == "reset_backups":
                continue
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
    print("기존 로컬 수집 산출물과 작업 대기열을 비웠습니다.")

def revalidate_site(hotels: list[dict]) -> None:
    site, secret = env("SITE_URL"), env("REVALIDATE_SECRET")
    if not site or not secret:
        print("SITE_URL/REVALIDATE_SECRET이 없어 운영 캐시 갱신을 건너뜁니다.")
        return
    paths = {"/", "/sitemap.xml"}
    for hotel in hotels:
        if hotel.get("slug"):
            paths.add("/hotels/" + str(hotel["slug"]))
        cc, region_slug = hotel.get("country_code"), hotel.get("region_slug")
        if cc:
            paths.add("/" + str(cc))
            if region_slug:
                paths.add("/" + str(cc) + "/" + str(region_slug))
    try:
        context = create_site_ssl_context()
    except Exception as exc:
        print("사이트 TLS 설정 오류:", exc)
        return
    for path in sorted(paths):
        request = Request(
            site.rstrip("/") + "/api/revalidate?path=" + quote(path, safe="/"),
            method="POST", headers={"X-Revalidate-Secret": secret},
        )
        try:
            with urlopen(request, timeout=20, context=context) as response:
                if response.status < 200 or response.status >= 300:
                    print("캐시 갱신 실패:", path, response.status)
        except Exception as exc:
            print("캐시 갱신 실패:", path, str(exc)[:180])


def main() -> int:
    load_dotenv(PIPELINE_DIR / ".env")
    print("주의: Supabase 모든 호텔 및 연결 통계, 로컬 호텔 JSON/이미지/수집 대기열을 초기화합니다.")
    print("현재 데이터는 pipeline/out/reset_backups에 백업됩니다.")
    if input("\n계속하려면 RESET ALL HOTELS를 입력하세요: ").strip() != "RESET ALL HOTELS":
        print("초기화를 취소했습니다.")
        return 0

    client = make_client()
    archive = OUT_DIR / "reset_backups" / datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
    # 원격 DB와 로컬 파일을 모두 복사 백업한 뒤에만 삭제를 시작한다.
    hotels = backup_database(client, archive)
    backup_local(archive)
    delete_database(client, hotels)
    clear_local()

    try:
        from git_deploy import deploy_reset
        deploy_reset()
    except Exception as exc:
        print("자동 Git 초기화 배포 실패:", str(exc)[:300])
        print("Git 상태를 확인한 뒤 data/hotels와 public/hotels 삭제를 수동으로 commit/push하세요.")

    revalidate_site(hotels)
    print("\n초기화가 완료됐습니다.")
    print("백업 위치:", archive)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
