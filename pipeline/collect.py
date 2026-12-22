"""호텔 1개 수집 → JSON 저장(+ Supabase 업로드). 목록 수집은 discover.py, 대량 실행은 batch.py, 갱신은 refresh.py.
  uv run python collect.py --expedia-url <링크> --dry-run      # 수집만 (pipeline/out/*.json + data/hotels/*.json)
  uv run python collect.py --expedia-url <링크> --publish      # 업로드 + 사이트 반영
흐름: Expedia(호텔명·사진·좌표) → 나라/지역 자동 판별 → 플랫폼별 평점·후기 → 한국어 후기 → 주변 정보(OSM) → 후기 분석 → 사이트용 JSON"""
import argparse, base64, datetime as dt, json, os, pathlib, re, urllib.parse as up, urllib.request
from dotenv import load_dotenv
from affiliate import create_affiliate_link, is_affiliate_url
from playwright.sync_api import sync_playwright
import health, sources
from analysis import analyze, lang_of, TOPIC_CATALOG
from llm_reviews import classify_reviews, translate_reviews
from content import make_summary
from facts import extract_facts
from images import download_images
from kakao import kakao_reviews
from nearby import nearby as osm_nearby, reverse_geo
from pipeline_status import collection_exit_code, deployment_allowed, publication_allowed, upload_error_guidance
from review_quality import evaluate_review_quality, platform_label
from platform_table import format_platform_table
from hotel_identity import HotelIdentityCheckError, HotelIdentityConflictError, resolve_existing_slug
from sources import DEFAULT_PLATFORMS, PLATFORMS, PRESETS, candidates, ko_from_title, korean_name, looks_blocked, resolve_expedia, rejected_location_platforms, sample_expedia, verify_candidates

HANGUL = re.compile(r"[\uac00-\ud7a3]")
OUT = pathlib.Path("out")

def add_common(ap):
    ap.add_argument("--platforms", default=",".join(DEFAULT_PLATFORMS), help="쉼표로 구분. 프리셋: default, all, kr(한국 플랫폼만)")
    ap.add_argument("--city", help="구글 지도 검색용 도시명(영문). 비우면 좌표로 자동 판별")
    ap.add_argument("--region", help="사이트에 표시할 지역명(예: 오사카). 비우면 좌표로 자동 판별")
    ap.add_argument("--area", help="--region과 같음(예전 옵션)")
    ap.add_argument("--region-slug", help="지역 주소(예: osaka). 비우면 자동")
    ap.add_argument("--country-code", help="나라 코드(예: jp, kr). 비우면 자동")
    ap.add_argument("--limit", type=int, default=300, help="플랫폼별 리뷰 표본 수")
    ap.add_argument("--ko-limit", type=int, default=300, help="한국어 후기 최대 수")
    ap.add_argument("--deep", action="store_true", help="리뷰를 더 많이 모은다(플랫폼별 800건, 네이버 600건). 시간이 훨씬 오래 걸림")
    ap.add_argument("--evidence", action="store_true", help="항목별 후기 예시를 기본 8개에서 최대 10개로 늘립니다")
    ap.add_argument("--headless", action="store_true", help="기본은 브라우저 창을 띄움(Expedia는 headless를 자주 차단)")
    ap.add_argument("--pause-on-block", action="store_true", help="봇 차단 화면이 보이면 멈추고, 브라우저에서 직접 확인(캡차 등)한 뒤 Enter로 이어간다")
    ap.add_argument("--ignore-health", action="store_true", help="연속 실패로 자동 제외된 플랫폼도 실행")
    ap.add_argument("--diagnose-platforms", action="store_true", help="전체 지정 플랫폼의 접근/차단/매칭/후기 수집을 소량 표본으로 진단하고 종료")
    ap.add_argument("--dry-run", action="store_true", help="업로드하지 않고 JSON만 저장")
    ap.add_argument("--publish", action="store_true", help="이전 버전 호환 옵션(현재는 리뷰 검수 기준 통과 시 자동 게시)")
    ap.add_argument("--debug", action="store_true", help="실패 시 HTML/스크린샷을 out/debug에 저장")
    ap.add_argument("--no-images", action="store_true", help="이미지를 내려받지 않고 Expedia 원격 URL만 사용")
    ap.add_argument("--no-nearby", action="store_true", help="주변 정보/지역 판별(OpenStreetMap)을 건너뜀")
    ap.add_argument("--no-site-data", action="store_true", help="data/hotels/<slug>.json(사이트용 데이터)을 만들지 않음")

def expand_platforms(spec):
    out = []
    for p in (x.strip() for x in spec.split(",")): out += PRESETS.get(p, [p])
    return [p for i, p in enumerate(out) if p and p not in out[:i]]

def open_ctx(p, headless=False):
    """설치된 Google Chrome과 프로젝트 전용 영속 프로필을 사용한다."""
    raw_slow_mo = (os.getenv("PLAYWRIGHT_SLOW_MO_MS") or "350").strip()
    try:
        slow_mo = max(0, min(5000, int(raw_slow_mo)))
    except ValueError:
        print("PLAYWRIGHT_SLOW_MO_MS 값이 올바르지 않아 기본값 350ms를 사용합니다.")
        slow_mo = 350

    print(
        "브라우저: 설치된 Google Chrome | "
        "프로필: .browser-profile | "
        f"Playwright 동작 간격: {slow_mo}ms"
    )
    try:
        return p.chromium.launch_persistent_context(
            ".browser-profile",
            channel="chrome",
            slow_mo=slow_mo,
            headless=headless,
            locale="en-US",
        )
    except Exception as exc:
        raise RuntimeError(
            "설치된 Google Chrome을 Playwright로 실행하지 못했습니다. "
            "다른 Chromium으로 자동 전환하지 않았습니다. "
            "Chrome 설치와 .browser-profile 사용 중인 프로세스를 확인하세요."
        ) from exc

def dump(page, tag):
    try: page.screenshot(path=str(OUT / "debug" / f"{tag}.png")); (OUT / "debug" / f"{tag}.html").write_text(page.content(), encoding="utf-8")
    except Exception as e: print("  debug 저장 실패:", e)

is_affiliate = is_affiliate_url

def resolve_collection_identity(info, args):
    """Reuse the canonical local/DB slug for the same Expedia listing ID."""
    expedia_id = str(info.get("expedia_id") or "").strip()
    proposed_slug = str(info.get("slug") or "").strip()
    if not expedia_id or not proposed_slug:
        return proposed_slug

    output_dir = OUT
    site_dir = pathlib.Path("..") / "data" / "hotels"
    supabase = None
    supabase_url = (os.getenv("SUPABASE_URL") or "").strip()
    supabase_key = supabase_service_key()
    if not getattr(args, "dry_run", False) and supabase_url and supabase_key:
        from supabase_client import create_supabase_client
        supabase = create_supabase_client(supabase_url, supabase_key)

    canonical = resolve_existing_slug(
        {"expedia_id": expedia_id, "name": info.get("name"), "lat_lng": info.get("lat_lng")},
        proposed_slug,
        output_dir=output_dir,
        site_dir=site_dir,
        supabase=supabase,
    )
    if canonical != proposed_slug:
        print(
            f"  [중복 방지] Expedia ID {expedia_id}가 기존 숙소와 일치합니다. "
            f"기존 slug '{canonical}'를 재사용합니다."
        )
    return canonical


def collect_one(page, url, a, affiliate_url=None):
    aff = affiliate_url or url
    if not is_affiliate_url(aff):
        print("추적 가능한 Expedia 제휴 링크가 없어 수집을 중단합니다.")
        return None
    (OUT / "debug").mkdir(parents=True, exist_ok=True); sources.DEBUG_DIR = OUT / "debug" if a.debug else None
    limit, ko_limit = (800, 600) if a.deep else (a.limit, a.ko_limit)
    if a.diagnose_platforms:
        limit = min(limit, 20)
    info = resolve_expedia(page, url)
    if info.get("redirect_resolved"):
        print("Expedia 제휴 링크 해석: 호텔 상세 주소 확인")
    else:
        print("Expedia 제휴 링크 해석: 호텔 상세 주소 미확인")
        if a.debug:
            final = up.urlsplit(info.get("final_url") or "")
            print(f"  마지막 주소: {final.netloc}{final.path}")
    try:
        info["slug"] = resolve_collection_identity(info, a)
    except HotelIdentityCheckError:
        raise
    except Exception as exc:
        raise HotelIdentityCheckError(
            "중복 확인을 완료하지 못해 수집을 중단했습니다. "
            "Supabase 0010 마이그레이션과 DB 연결을 확인하세요: "
            f"{type(exc).__name__}: {str(exc)[:180]}"
        ) from exc
    print(
        f"숙소 확인: {info['name'] or '이름 미확인'} | "
        f"Expedia {info['rating'] if info['rating'] is not None else '-'}점 "
        f"({(info['review_count'] or 0):,}건) | 이미지 {len(info['images'])}장"
    )
    if a.debug and (info["blocked"] or info["error"] or not info["rating"]): dump(page, "expedia")
    if info["blocked"]:
        print("  ! Expedia 접근 제한 확인: 현재 숙소는 Expedia 출처 차단 상태로 진단 기록합니다.")
        health.record_blocked(
            "expedia",
            "Expedia hotel detail challenge",
            status_code=info.get("http_status"),
        )
    if not info["name"]: print("호텔명을 얻지 못해 건너뜁니다. out/debug/expedia.* 를 확인하세요."); return None
    ll = info.get("lat_lng")
    geo = (reverse_geo(*ll) or {}) if (ll and not a.no_nearby) else {}
    slug_geo = sources.location_from_expedia_slug(info.get("slug"))
    city = a.city or geo.get("city_en") or slug_geo.get("city_en")
    area = a.region or a.area or geo.get("region") or slug_geo.get("region")
    cc = (a.country_code or geo.get("country_code") or slug_geo.get("country_code") or "").lower() or None
    region_slug = a.region_slug or geo.get("region_slug") or slug_geo.get("region_slug")
    country = geo.get("country") or slug_geo.get("country") or cc or "미확인"
    location_words = list(dict.fromkeys(
        value for value in (
            city,
            area,
            geo.get("place"),
            slug_geo.get("city_ko"),
        ) if value
    ))
    print(f"지역: {country} / {area or '미확인'} ({region_slug or '미확인'}) / 검색용 도시명 {city or '미확인'}")
    ko_variants = sources.korean_name_variants(info["name"], info.get("slug"))
    ko = ko_variants[0] if ko_variants else None
    if ko_variants:
        print("한국어 검색명:", " / ".join(ko_variants), flush=True)
    else:
        print("한국어 검색명: 생성 가능한 별칭 없음 (LLM_URL 또는 별칭 사전 확인)", flush=True)
    variants = lambda: list(dict.fromkeys([info["name"]] + ko_variants))
    results, queue, reviews, plist = [], {}, [], expand_platforms(a.platforms)
    platform_text_counts: dict[str, int] = {}
    platform_attempts: list[dict] = []
    navigation_state = {
        "status_code": None,
        "blocked_status": None,
        "blocked_url": None,
        "target_host": None,
    }

    def on_platform_response(response):
        try:
            response_host = (up.urlparse(response.url).hostname or "").lower()
            target_host = (navigation_state.get("target_host") or "").lower()
            same_platform = bool(
                target_host
                and (response_host == target_host or response_host.endswith("." + target_host))
            )
            if (
                same_platform
                and response.status in (403, 429)
                and any(token in response.url.lower() for token in ("review", "comment", "graphql", "rating"))
            ):
                navigation_state["blocked_status"] = response.status
                navigation_state["blocked_url"] = response.url[:500]
            if (
                response.request.resource_type == "document"
                and response.frame == page.main_frame
            ):
                navigation_state["status_code"] = response.status
        except Exception:
            pass

    page.on("response", on_platform_response)

    def take(r):  # 본문은 분석용으로만 보관하고 JSON에는 저장하지 않는다.
        d = dict(r.__dict__)
        texts = d.pop("texts", []) or []
        platform_text_counts[d["platform"]] = len(texts)
        for is_ko, score, text_value in texts:
            reviews.append({
                "source": d["platform"], "score10": score, "text": text_value,
                "ko": is_ko, "lang": lang_of(text_value),
            })
        return d

    def record_attempt(
        key,
        status,
        *,
        title="",
        note="",
        review_count=0,
        page_accessible=None,
        candidate_url=None,
        http_status=None,
        name_match=None,
        city_match=None,
        review_diagnostics=None,
        site_accessible=None,
        authentication_required=None,
    ):
        item = {
            "platform": key,
            "status": status,
            "title": str(title or "")[:90],
            "note": str(note or "")[:240],
            "review_count": int(review_count or 0),
            "collected_texts": platform_text_counts.get(key, 0),
        }
        if page_accessible is not None:
            item["page_accessible"] = bool(page_accessible)
        if site_accessible is not None:
            item["site_accessible"] = bool(site_accessible)
        if authentication_required is not None:
            item["authentication_required"] = bool(authentication_required)
        if candidate_url:
            item["candidate_url"] = str(candidate_url)[:500]
        if http_status is not None:
            item["http_status"] = http_status
        if name_match is not None:
            item["name_match"] = bool(name_match)
        if city_match is not None:
            item["city_match"] = bool(city_match)
        if review_diagnostics:
            item["review_diagnostics"] = review_diagnostics
        platform_attempts.append(item)

    if "expedia" in plist:
        if info["blocked"]:
            health.record_blocked("expedia", "Expedia 숙소 상세 페이지 차단")
            record_attempt("expedia", "blocked", title=info["name"], note="상세 페이지 접근 제한")
        elif info["rating"] or info["review_count"]:
            health.record_accessible("expedia", "hotel_detail_loaded")
            navigation_state.update({
                "target_host": "expedia.com",
                "blocked_status": None,
                "blocked_url": None,
                "status_code": None,
            })
            sample_limit = limit if a.diagnose_platforms else 300
            r = sample_expedia(
                page,
                info["final_url"],
                info["rating"],
                info["review_count"],
                limit=sample_limit,
                initial_status=info.get("http_status"),
            )
            r.url = aff
            if navigation_state.get("blocked_status") in (403, 429) or looks_blocked(page):
                health.record_blocked("expedia", "Expedia 후기 표본 요청 중 차단 화면")
                record_attempt(
                    "expedia",
                    "blocked",
                    title=info["name"],
                    note="상세 페이지는 열렸지만 후기 요청 중 접근 제한",
                    page_accessible=True,
                    candidate_url=info["final_url"],
                    http_status=navigation_state.get("blocked_status") or (getattr(r, "diagnostics", {}) or {}).get("http_status"),
                    review_diagnostics={
                        **(getattr(r, "diagnostics", {}) or {}),
                        "blocked_response_url": navigation_state.get("blocked_url"),
                    } if a.diagnose_platforms else None,
                )
            else:
                results.append(take(r))
                collected = platform_text_counts.get("expedia", 0)
                status = "review_success" if collected >= 20 else "rating_only"
                health.record_accessible("expedia", "review_page_loaded")
                record_attempt(
                    "expedia",
                    status,
                    title=info["name"],
                    note=r.note,
                    review_count=r.count_all,
                    page_accessible=True,
                    candidate_url=info["final_url"],
                    http_status=(getattr(r, "diagnostics", {}) or {}).get("http_status"),
                    review_diagnostics=getattr(r, "diagnostics", {}) if a.diagnose_platforms else None,
                )
        else:
            record_attempt("expedia", "no_rating", title=info["name"], note="공식 평점과 리뷰 수를 읽지 못함")
            if info.get("error"):
                health.record_error("expedia", info["error"])

    for key in [name for name in plist if name != "expedia"]:
        cfg = PLATFORMS.get(key)
        if not cfg:
            record_attempt(key, "unknown", note="등록되지 않은 플랫폼 코드")
            continue
        if not a.ignore_health and not a.diagnose_platforms and health.should_skip(key):
            record_attempt(key, "health_skip", note="연속 실패로 7일 제외 중")
            continue

        def run():
            navigation_state.update({
                "status_code": None,
                "blocked_status": None,
                "blocked_url": None,
                "target_host": cfg.get("domain") or str(cfg.get("site") or "").split("/")[0],
            })
            if "direct" in cfg:
                result = cfg["direct"](page, variants(), city, limit)
                status_code = navigation_state.get("status_code")
                if navigation_state.get("blocked_status") in (403, 429) or status_code in (403, 429) or looks_blocked(page):
                    raise sources.PlatformBlockedError(
                        "대상 플랫폼 직접 수집 중 접근 제한"
                        + (f" (HTTP {status_code})" if status_code else "")
                    )
                if status_code is not None and status_code >= 500:
                    raise RuntimeError(f"대상 플랫폼 서버 오류 (HTTP {status_code})")
                return result, key
            possible = candidates(page, key, variants(), city_words=location_words)
            if not possible:
                return None, "search0"
            # URL pattern is only discovery. Verify both property name and city on page content.
            chosen = verify_candidates(
                page,
                possible,
                info["name"],
                city_words=location_words,
                name_variants=ko_variants,
            )
            if not chosen:
                queue[key] = possible[:5]
                if any((item.get("verification") or {}).get("blocked") for item in possible):
                    raise sources.PlatformBlockedError("후보 검증 중 대상 플랫폼이 접근 제한을 반환했습니다.")
                verified_pages = [
                    item.get("verification") for item in possible
                    if isinstance(item.get("verification"), dict)
                    and "name_match" in item["verification"]
                ]
                if not verified_pages and any(
                    (item.get("verification") or {}).get("error") for item in possible
                ):
                    raise RuntimeError("후보 상세 페이지 확인 중 네트워크/서버 오류가 발생했습니다.")
                return None, f"nomatch|{possible[0]['score']}|{possible[0]['title'][:60]}"
            result = cfg["fetch"](page, chosen["url"], limit)
            status_code = navigation_state.get("status_code")
            if navigation_state.get("blocked_status") in (403, 429) or status_code in (403, 429) or looks_blocked(page):
                raise sources.PlatformBlockedError(
                    "후기 수집 요청 중 접근 제한 화면"
                    + (f" (HTTP {status_code})" if status_code else "")
                )
            if status_code is not None and status_code >= 500:
                raise RuntimeError(f"대상 플랫폼 서버 오류 (HTTP {status_code})")
            return result, chosen["title"]

        try:
            result, title = run()
            if result is None:
                if title == "search0":
                    record_attempt(key, "search0", note="검색 결과 없음; 플랫폼 차단 여부는 미확인")
                else:
                    _, score, candidate_title = title.split("|", 2)
                    checks = [
                        item for item in queue.get(key, [])
                        if isinstance(item.get("verification"), dict)
                    ]
                    auth_required = [
                        item for item in checks
                        if item["verification"].get("authentication_required")
                    ]
                    accessible = [
                        item for item in checks
                        if item["verification"].get("page_accessible")
                    ]
                    name_hits = [
                        item for item in accessible
                        if item["verification"].get("name_match")
                    ]
                    city_misses = [
                        item for item in name_hits
                        if not item["verification"].get("city_match")
                    ]
                    if auth_required and not name_hits:
                        health.record_accessible(key, "authentication_required")
                        best = auth_required[0]
                        verification = best["verification"]
                        record_attempt(
                            key,
                            "login_required",
                            title=best.get("title") or candidate_title,
                            note=f"후보 {len(auth_required)}건이 로그인 화면으로 이동해 숙소 상세 페이지를 확인하지 못함",
                            page_accessible=False,
                            site_accessible=bool(verification.get("site_accessible")),
                            authentication_required=True,
                            candidate_url=best.get("url"),
                            http_status=verification.get("http_status"),
                        )
                    elif accessible:
                        health.record_accessible(key, "candidate_pages_reached")
                        best = max(accessible, key=lambda item: item.get("score", 0))
                        verification = best["verification"]
                        note = (
                            f"후보 페이지 {len(accessible)}건 접근 확인, "
                            f"이름 일치 {len(name_hits)}건, "
                            f"도시 불일치 {len(city_misses)}건"
                        )
                        record_attempt(
                            key,
                            "page_accessible",
                            title=best.get("title") or candidate_title,
                            note=note,
                            page_accessible=True,
                            candidate_url=best.get("url"),
                            http_status=verification.get("http_status"),
                            name_match=verification.get("name_match"),
                            city_match=verification.get("city_match"),
                        )
                    else:
                        record_attempt(
                            key,
                            "match_failed",
                            title=candidate_title,
                            note=f"최고 후보 유사도 {score}; 페이지 접근/숙소 검증 결과를 확인할 수 없음",
                            page_accessible=False,
                        )
                continue

            empty = lambda item: item.rating_all is None and item.rating_kr is None and not item.texts
            if looks_blocked(page):
                if a.pause_on_block and not a.headless:
                    input(f"  [{key}] 접근 제한 화면을 확인했습니다. 허용된 수동 확인 후 Enter를 누르면 재시도합니다... ")
                    result, title = run()
                    if result is None or looks_blocked(page):
                        record_attempt(key, "blocked", note="수동 확인 후에도 접근 제한")
                        health.record_blocked(key, "manual retry remained blocked")
                        if a.debug:
                            dump(page, key)
                        continue
                else:
                    record_attempt(key, "blocked", title=title, note="접근 제한 화면")
                    health.record_blocked(key, "challenge page after collection")
                    if a.debug:
                        dump(page, key)
                    continue

            if not ko and HANGUL.search(title):
                ko = ko_from_title(title)
            row = take(result)
            collected = platform_text_counts.get(key, 0)
            results.append(row)
            health.record_accessible(key, "matched_property_page_loaded")
            status = (
                "review_success" if collected >= 20
                else "few_reviews" if collected > 0
                else "rating_only" if (result.rating_all is not None or result.rating_kr is not None)
                else "page_accessible"
            )
            review_diagnostics = getattr(result, "diagnostics", {}) or {}
            record_attempt(
                key,
                status,
                title=title,
                note=result.note,
                review_count=max(result.count_all or 0, result.count_kr or 0),
                page_accessible=True,
                candidate_url=getattr(result, "url", None),
                http_status=review_diagnostics.get("http_status"),
                name_match=True,
                city_match=True if location_words else None,
                review_diagnostics=review_diagnostics if a.diagnose_platforms else None,
            )
            if a.debug and empty(result):
                dump(page, key)
        except sources.DiscoveryBlockedError as exc:
            record_attempt(key, "search_blocked", note=f"검색엔진 차단(대상 플랫폼 차단 아님): {str(exc)[:100]}")
            health.record_error(key, str(exc), status="discovery_blocked")
        except sources.PlatformBlockedError as exc:
            record_attempt(
                key,
                "blocked",
                note=str(exc),
                page_accessible=bool(navigation_state.get("status_code") in range(200, 400)),
                http_status=navigation_state.get("blocked_status") or navigation_state.get("status_code"),
                review_diagnostics={
                    "blocked_response_url": navigation_state.get("blocked_url"),
                } if a.diagnose_platforms and navigation_state.get("blocked_url") else None,
            )
            health.record_blocked(
                key,
                str(exc),
                status_code=navigation_state.get("blocked_status") or navigation_state.get("status_code"),
            )
            if a.debug:
                dump(page, key)
        except Exception as exc:
            if looks_blocked(page):
                record_attempt(key, "blocked", note=f"차단 화면 감지: {type(exc).__name__}")
                health.record_blocked(key, f"{type(exc).__name__}: {str(exc)[:160]}")
            else:
                record_attempt(key, "error", note=f"{type(exc).__name__}: {str(exc)[:120]}")
                health.record_error(key, f"{type(exc).__name__}: {str(exc)[:180]}")
            if a.debug:
                dump(page, key)

    print()
    print(format_platform_table(platform_attempts, platform_label))

    if a.diagnose_platforms:
        diagnostic_dir = OUT / "platform_diagnostics"
        diagnostic_dir.mkdir(parents=True, exist_ok=True)
        diagnostic_path = diagnostic_dir / f"{info['slug'] or 'hotel'}.json"
        diagnostic = {
            "mode": "platform_diagnostic",
            "created_at": dt.datetime.now().astimezone().isoformat(),
            "hotel": {
                "name": info.get("name"),
                "slug": info.get("slug"),
                "expedia_id": info.get("expedia_id"),
                "country": country,
                "city": city,
                "region": area,
                "location_source": (geo or slug_geo).get("source") or ("reverse_geocode" if geo else "unknown"),
            },
            "search_variants": variants(),
            "location_words": location_words,
            "limit_per_platform": limit,
            "attempts": platform_attempts,
            "health": {item["platform"]: health.inspect(item["platform"]) for item in platform_attempts},
            "review_rows_found": platform_text_counts,
            "platform_results": [
                {
                    "platform": row.get("platform"),
                    "url": row.get("url"),
                    "rating_all": row.get("rating_all"),
                    "count_all": row.get("count_all"),
                    "rating_kr": row.get("rating_kr"),
                    "count_kr": row.get("count_kr"),
                    "sample_n": row.get("sample_n"),
                    "diagnostics": row.get("diagnostics") or {},
                }
                for row in results
            ],
            "candidate_review_queue": queue,
        }
        diagnostic_path.write_text(json.dumps(diagnostic, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"플랫폼 진단 결과 저장: {diagnostic_path}")
        print("진단 전용 실행이므로 LLM 번역/분류, Supabase 업로드, 사이트 JSON 저장은 수행하지 않았습니다.")
        try:
            page.remove_listener("response", on_platform_response)
        except Exception:
            pass
        return {
            "diagnostic_only": True,
            "info": {"name": info.get("name"), "slug": info.get("slug")},
            "platform_attempts": platform_attempts,
            "diagnostic_path": str(diagnostic_path),
        }

    try:
        page.remove_listener("response", on_platform_response)
    except Exception:
        pass

    if ko:
        print(f"  (한국어 후기) 카카오 검색 대상: {ko}", flush=True)
        kakao_items = kakao_reviews(ko, min(ko_limit, 200))
        reviews.extend(kakao_items)
        print(f"  (한국어 후기) 카카오 검색 결과: {len(kakao_items)}건 추가", flush=True)
    else:
        print("  (한국어 후기) 한국어 호텔명을 확인하지 못해 추가 검색을 건너뜁니다.", flush=True)
    review_quality = evaluate_review_quality(results, platform_text_counts)
    print(
        f"\n[리뷰 수집 검수] {review_quality['successful_platforms']}/"
        f"{review_quality['eligible_platforms']}개 플랫폼 성공 "
        f"({review_quality['coverage_percent']:.1f}%) · "
        f"본문 {review_quality['total_collected_reviews']:,}건 · "
        f"기준 {'통과' if review_quality['passed'] else '미달'}"
    )
    if not review_quality["passed"]:
        quarantine_dir = OUT / "quarantine"
        quarantine_dir.mkdir(parents=True, exist_ok=True)
        safe_info = {
            key: value for key, value in info.items()
            if key not in {"page_text", "images", "final_url"}
        }
        safe_info["image_count"] = len(info.get("images") or [])
        quarantine_payload = {
            "status": "quarantined",
            "reason": "review_quality_gate_failed",
            "info": safe_info,
            "platform_results": results,
            "platform_attempts": platform_attempts,
            "review_queue": queue,
            "review_quality": review_quality,
            "created_at": dt.datetime.now().astimezone().isoformat(),
        }
        stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        quarantine_path = quarantine_dir / f"{info['slug'] or 'hotel'}_{stamp}.json"
        quarantine_path.write_text(
            json.dumps(quarantine_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print("등록 보류: 리뷰 수집 검수 기준을 충족하지 못했습니다.")
        for reason in review_quality["reasons"]:
            print(f"  - {reason}")
        print(f"검수 보고서: {quarantine_path}")
        print("기존에 등록된 숙소 정보는 변경하지 않았습니다.")
        return {
            "_quarantined": True,
            "info": {"slug": info.get("slug")},
            "review_quality": review_quality,
            "_pipeline": {"validation": {"status": "quarantined", "ok": False}},
        }

    print(f"\n[후기 분석] 원문 {len(reviews):,}건 수집 완료. LLM 번역을 시작합니다.", flush=True)
    translation_stats = translate_reviews(reviews)
    if translation_stats.get("stopped_early"):
        classification_stats = {
            "enabled": True, "classified": 0, "failed": 0,
            "skipped": len(reviews), "stopped_early": True,
        }
        print("후기 분류는 번역 JSON 오류가 반복되어 생략했습니다.", flush=True)
    else:
        classification_stats = classify_reviews(reviews, TOPIC_CATALOG)
    analysis = analyze(reviews, evidence=a.evidence)
    if analysis:
        for source in analysis["sources"]:
            platform = next((r for r in results if r.get("platform") == source["source"]), None)
            source["collected_texts"] = source["n"]
            source["total_reviews"] = (platform or {}).get("count_all")
        print(f"외국어 후기 번역: {translation_stats['translated']}건 완료" if translation_stats["enabled"] else "외국어 후기 번역: 비활성화")
        if classification_stats.get("stopped_early"):
            print("후기 감정 분류: JSON 응답 오류 반복으로 중단")
        elif classification_stats["enabled"]:
            print(f"후기 감정 분류: {classification_stats['classified']}건 완료 / {classification_stats['failed']}건 미분류")
        else:
            print("후기 감정 분류: 모델 접속 설정이 없어 미실행")
        for source in analysis["sources"]:
            total = source.get("total_reviews")
            total_label = f" / 플랫폼 전체 평점 모수 {total:,}건" if isinstance(total, int) and total else ""
            print(f"  [리뷰 표본] {source['label']}: 텍스트 {source['collected_texts']}건 (한국어 {source['ko']}건){total_label}")
    if analysis:
        sat, srcs, lg = analysis["satisfaction"], ", ".join(f"{s['label']} {s['n']}건" for s in analysis["sources"]), analysis["langs"]
        print(f"후기 분석: 총 {analysis['n']}건(한국어 {lg.get('ko', 0)} · 영어 {lg.get('en', 0)} · 기타 {analysis['n'] - lg.get('ko', 0) - lg.get('en', 0)}) [{srcs}]")
        print("  한국인 후기 감정: " + (f"{analysis['n_used']}건 중 만족 {sat['satisfied']}% / 복합 {sat['mixed']}% / 보통 {sat['neutral']}% / 불만족 {sat['dissatisfied']}%" if sat else "분류된 한국어 후기 없음")
              + f" | 항목 {len(analysis['topics'])}개 감지")
    else: print("후기 텍스트를 하나도 못 모아 분석을 건너뜁니다. (--debug 로그의 (진단:...) 줄과 네이버 키 설정을 확인하세요)")
    if not any(r.get("rating_all") or r.get("rating_kr") for r in results) and not analysis:
        print("평점도 후기도 하나도 못 모아서 이 숙소는 저장하지 않습니다. (Expedia 차단 여부와 위 로그를 확인하세요)"); return None
    page_text = info.pop("page_text", "")
    facts = extract_facts(page_text)
    if a.debug and page_text: (OUT / "debug" / "expedia_text.txt").write_text(page_text[:30000], encoding="utf-8")
    near = None if (a.no_nearby or not ll) else osm_nearby(*ll)
    if geo.get("place"): facts["place"] = geo["place"]
    if near: facts["nearby"] = near; facts["stations"] = []        # 지도 데이터가 있으면 페이지 텍스트로 추측한 역 정보는 버린다
    print(f"facts: 편의시설 {len(facts['amenities'])}개, 체크인 {facts['checkin']}, 체크아웃 {facts['checkout']}, 성급 {facts['stars']}"
          + (f" | 주변 역 {len(near['stations'])}곳, 편의점 {near['counts']['convenience']}곳(400m), 술집 {near['counts']['bar']}곳(150m)" if near else " | 주변 정보 없음"))
    images = info["images"][:10] if a.no_images else (download_images(info["images"], info["slug"], 10, request=page.context.request) or info["images"][:10])
    print(f"이미지 {len(images)}장 {'(원격 URL)' if images and images[0].startswith('http') else '→ public/hotels/' + info['slug'] + '/'}")
    info["images_final"], info["facts"] = images, facts
    summary = make_summary(results, analysis); print("소개 문장:", summary)
    nat = (next((r for r in results if r.get("sample_all") and r.get("rating_kr") and r["count_kr"] >= 20 and r.get("nations")), None)
           or next((r for r in results if r.get("nations")), None))
    extra = {"analysis": analysis, "review_quality": review_quality,
             "lat": ll[0] if ll else None, "lng": ll[1] if ll else None, "nations_source": (nat or {}).get("platform"),
             "area": area, "region": area, "region_slug": region_slug, "country_code": cc, "country": geo.get("country")}
    payload = {"info": info, "results": results, "review_queue": queue,
               "platform_attempts": platform_attempts, "review_quality": review_quality,
               "name_ko": ko, "summary_ko": summary, "affiliate_url": aff, **extra}
    (OUT / f"{info['slug'] or 'hotel'}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if not a.no_site_data:   # 사이트가 읽는 데이터: 커밋하면 Vercel에 반영된다
        site = pathlib.Path("..") / "data" / "hotels"; site.mkdir(parents=True, exist_ok=True)
        keep = ("platform", "url", "rating_all", "count_all", "rating_kr", "count_kr", "sample_all", "sample_n", "kr_basis")
        sd = {"slug": info["slug"], "expedia_id": info.get("expedia_id"), "name_en": info["name"], "name_ko": ko or info["name"], "affiliate_url": aff, "images": images, "summary_ko": summary,
              "stars": facts.get("stars"), "facts": facts, "platforms": [{k: r.get(k) for k in keep} for r in results], "nations": (nat or {}).get("nations", []),
              "updated_at": dt.date.today().isoformat(), **extra}
        (site / f"{info['slug']}.json").write_text(json.dumps(sd, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"사이트 데이터: data/hotels/{info['slug']}.json  → 저장소 루트에서 git add data public && git commit && git push 하면 Vercel에 반영돼요")
    print(f"저장: pipeline/out/{info['slug'] or 'hotel'}.json  (웹은 저장소 루트에서 npm run dev로 로컬 미리보기)")
    pipeline_status = {
        "collection": {"status": "completed", "ok": True},
        "raw_backup": {"status": "saved", "ok": True},
        "validation": {"status": "passed", "ok": True},
        "local_data": {"status": "saved" if not a.no_site_data else "disabled", "ok": not a.no_site_data},
        "supabase_upload": {"status": "not_requested" if a.dry_run else "pending", "ok": False},
        "supabase_publish": {"status": "not_requested" if a.dry_run else "pending", "ok": False},
        "revalidation": {"status": "not_requested" if a.dry_run else "pending", "ok": False},
    }
    if a.dry_run:
        print("--dry-run: Supabase 업로드는 하지 않았습니다. 로컬 JSON만 저장했습니다.")
        pipeline_status["supabase_upload"] = {"status": "dry_run", "ok": False}
        pipeline_status["supabase_publish"] = {"status": "dry_run", "ok": False}
        pipeline_status["revalidation"] = {"status": "dry_run", "ok": False}
    else:
        try:
            result = upload(a, aff, info, ko, results, summary, extra, queue=queue, review_quality=review_quality)
            pipeline_status["supabase_upload"] = {
                "status": "uploaded" if result.get("uploaded") else result.get("status", "failed"),
                "ok": bool(result.get("uploaded")),
                "reason": result.get("reason"),
            }
            pipeline_status["supabase_publish"] = {
                "status": "published" if result.get("published") else result.get("publish_status", "not_published"),
                "ok": bool(result.get("published")),
            }
            pipeline_status["revalidation"] = result.get("revalidation") or {"status": "not_run", "ok": False}
        except Exception as e:
            from supabase_client import certificate_error_guidance, is_certificate_verification_error
            detail = certificate_error_guidance() if is_certificate_verification_error(e) else upload_error_guidance(e)
            print("업로드 실패:", detail)
            pipeline_status["supabase_upload"] = {"status": "failed", "ok": False, "error": detail[:300]}
            pipeline_status["supabase_publish"] = {"status": "not_published", "ok": False}
            pipeline_status["revalidation"] = {"status": "not_run", "ok": False}
    payload["_pipeline"] = pipeline_status
    (OUT / f"{info['slug'] or 'hotel'}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("처리 상태:", {k: v["status"] for k, v in pipeline_status.items()})
    return payload

def key_problem(key):
    """SUPABASE_SERVICE_KEY에 anon/publishable 키를 넣은 흔한 실수를 감지한다"""
    if key.startswith("sb_publishable_"): return "publishable"
    parts = key.split(".")
    if len(parts) == 3:
        try:
            if json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4))).get("role") == "anon": return "anon"
        except Exception: pass
    return None

def supabase_service_key():
    """Prefer the current Supabase secret key; retain the legacy variable as fallback."""
    return (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_KEY") or "").strip()




def upload(a, aff, info, ko, results, summary, extra, queue=None, review_quality=None):
    from supabase_client import create_supabase_client
    # The caller must pass the same cross-platform quality result checked by collect_one.
    # Do not allow a direct/accidental upload to bypass the review quality gate.
    if not publication_allowed(review_quality):
        print("리뷰 수집 검수 기준을 통과하지 않아 Supabase 업로드/게시를 건너뜁니다.")
        return {"status": "blocked_by_review_quality", "uploaded": False, "published": False, "reason": "review_quality_gate_not_passed"}

    url = (os.getenv("SUPABASE_URL") or "").strip()
    key = supabase_service_key()
    if not url and not key:
        print("Supabase 접속 정보가 없어 업로드를 건너뜁니다. (결과는 out/*.json에 저장됨)")
        return {"status": "not_configured", "uploaded": False, "published": False, "reason": "supabase_credentials_missing"}
    if not url or not key:
        print("Supabase 접속 정보가 일부만 설정됐습니다. SUPABASE_URL과 SUPABASE_SECRET_KEY를 모두 확인하세요.")
        return {"status": "incomplete_configuration", "uploaded": False, "published": False, "reason": "supabase_credentials_incomplete"}
    bad = key_problem(key)
    if bad:
        reason = f"invalid_supabase_key:{bad}"
        print(f"SUPABASE_SECRET_KEY 또는 SUPABASE_SERVICE_KEY에 {bad} 키가 들어 있습니다. Supabase > Project Settings > API Keys에서 service_role(또는 Secret) 키를 넣으세요. (anon 키에 쓰기 권한을 주지 마세요)")
        return {"status": "invalid_credentials", "uploaded": False, "published": False, "reason": reason}
    sb = create_supabase_client(url, key)
    pair = max((r for r in results if r.get("rating_kr") and r.get("sample_all") and r["count_kr"] >= 20), key=lambda r: r["count_kr"], default=None)
    # Review-quality gate is the publication threshold; no second Korean/sample-size gate.
    published = publication_allowed(review_quality)
    nat = pair or next((r for r in results if r.get("nations")), None)
    rows = sb.table("hotels").upsert({"slug": info["slug"], "expedia_id": info.get("expedia_id"), "name_ko": ko or info["name"], "name_en": info["name"], "affiliate_url": aff,
        "images": (info.get("images_final") or info["images"][:8]), "hero_image": (info.get("images_final") or info["images"][:1] or [None])[0], "facts": info.get("facts"),
        "stars": (info.get("facts") or {}).get("stars"), "summary_ko": summary, "published": published, **extra}, on_conflict="slug").execute().data
    if not rows:
        raise RuntimeError("Supabase hotels upsert returned no row")
    h = rows[0]
    for r in results:
        sb.table("platform_ratings").upsert({"hotel_id": h["id"], "platform": r["platform"], "url": r["url"], "rating_all": r["rating_all"], "count_all": r["count_all"],
            "rating_kr": r["rating_kr"], "count_kr": r["count_kr"], "sample_all": r.get("sample_all"), "sample_n": r.get("sample_n"), "kr_basis": r.get("kr_basis")}).execute()
    nations = nat["nations"] if nat else []
    for n in nations:
        sb.table("nationality_stats").upsert({"hotel_id": h["id"], **n}).execute()

    # 새 결과를 먼저 upsert한 뒤 이번 수집에서 사라진 하위 행만 정리해 이전 값이 남지 않게 한다.
    current_platforms = {r["platform"] for r in results}
    old_platforms = sb.table("platform_ratings").select("platform").eq("hotel_id", h["id"]).execute().data or []
    for old in old_platforms:
        if old["platform"] not in current_platforms:
            sb.table("platform_ratings").delete().eq("hotel_id", h["id"]).eq("platform", old["platform"]).execute()
    current_countries = {n["country"] for n in nations}
    old_countries = sb.table("nationality_stats").select("country").eq("hotel_id", h["id"]).execute().data or []
    for old in old_countries:
        if old["country"] not in current_countries:
            sb.table("nationality_stats").delete().eq("hotel_id", h["id"]).eq("country", old["country"]).execute()
    # 같은 이름의 타 도시 숙소로 판정되어 자동 매칭에서 제외된 플랫폼의 과거 평점도 제거한다.
    # 이번 실행에서 정상 검증된 다른 플랫폼 데이터는 유지한다.
    for platform in rejected_location_platforms(queue or {}):
        sb.table("platform_ratings").delete().eq("hotel_id", h["id"]).eq("platform", platform).execute()
        print(f"  [데이터 정합성] 지역 불일치 후보로 {platform}의 기존 평점을 삭제했습니다.")

    print("Supabase 업로드 완료, published =", published)
    revalidation = revalidate(info["slug"]) if published else {"status": "not_published", "ok": False}
    publish_status = "published" if published else "quality_gate_not_met"
    return {
        "status": "published" if published else "uploaded_unpublished",
        "uploaded": True,
        "published": published,
        "publish_status": publish_status,
        "revalidation": revalidation,
    }

def revalidate(slug):
    site, secret = os.getenv("SITE_URL"), os.getenv("REVALIDATE_SECRET")
    if not (site and secret):
        print("SITE_URL/REVALIDATE_SECRET이 없어 즉시 갱신은 건너뜁니다(사이트는 최대 1시간 뒤 반영).")
        return {"status": "not_configured", "ok": False}
    req = urllib.request.Request(
        f"{site.rstrip('/')}/api/revalidate?path={up.quote(f'/hotels/{slug}')}",
        method="POST",
        headers={"X-Revalidate-Secret": secret},
    )
    try:
        from site_tls import create_site_ssl_context
        status = urllib.request.urlopen(
            req, timeout=30, context=create_site_ssl_context()
        ).status
        print("사이트 갱신:", status)
        print(f"페이지: {site.rstrip('/')}/hotels/{slug}")
        return {"status": "succeeded" if 200 <= status < 300 else "failed", "ok": 200 <= status < 300, "http_status": status}
    except Exception as e:
        print("사이트 갱신 실패:", e)
        return {"status": "failed", "ok": False, "error": str(e)[:300]}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expedia-url", required=True, help="Expedia 숙소 주소 또는 Creator 제휴 링크")
    add_common(ap)
    a = ap.parse_args()
    if a.diagnose_platforms:
        # A diagnostic must not access Supabase, download images, or write public site data.
        a.dry_run = True
        a.no_images = True
        a.no_nearby = True
        a.no_site_data = True
    load_dotenv()

    with sync_playwright() as playwright:
        context = open_ctx(playwright, a.headless)
        try:
            page = context.new_page()
            input_url = a.expedia_url.strip()
            if is_affiliate_url(input_url):
                tracked_url = input_url
            else:
                print("Creator Toolbox에서 이 숙소의 추적 링크를 자동으로 생성합니다.")
                tracked_url = create_affiliate_link(page, input_url)

            if not is_affiliate_url(tracked_url):
                print("제휴 링크를 확인하지 못해 수집을 진행하지 않았습니다.")
                raise SystemExit(2)

            result = collect_one(page, input_url, a, affiliate_url=tracked_url)
            if result is None:
                raise SystemExit(2)
            if result.get("diagnostic_only"):
                return
            if result.get("_quarantined"):
                raise SystemExit(3)
            if not a.dry_run and not a.no_site_data:
                if deployment_allowed(result):
                    from git_deploy import deploy_generated
                    deploy_generated([result.get("info", {}).get("slug")])
                else:
                    print("Git 배포 건너뜀: Supabase 업로드가 완료된 숙소만 자동 배포합니다.")

            exit_code = collection_exit_code(result, dry_run=a.dry_run)
            if exit_code:
                print(
                    "수집 원본과 로컬 JSON은 저장했지만 Supabase 업로드가 완료되지 않아 "
                    "실패 종료 코드(1)를 반환합니다."
                )
                raise SystemExit(exit_code)
        except HotelIdentityCheckError as exc:
            print(f"숙소 중복 확인 실패: {exc}")
            raise SystemExit(4)
        except KeyboardInterrupt:
            print("\n수집 작업을 사용자 요청으로 중단했습니다.")
            raise SystemExit(130)
        finally:
            try:
                context.close()
            except Exception:
                # KeyboardInterrupt may already have closed the Playwright context.
                pass

if __name__ == "__main__": main()
