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
from pipeline_status import collection_exit_code, upload_error_guidance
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
    ap.add_argument("--dry-run", action="store_true", help="업로드하지 않고 JSON만 저장")
    ap.add_argument("--publish", action="store_true", help="Supabase의 published=true 품질 게이트를 강제로 통과 (테스트/수동 승인용)")
    ap.add_argument("--debug", action="store_true", help="실패 시 HTML/스크린샷을 out/debug에 저장")
    ap.add_argument("--no-images", action="store_true", help="이미지를 내려받지 않고 Expedia 원격 URL만 사용")
    ap.add_argument("--no-nearby", action="store_true", help="주변 정보/지역 판별(OpenStreetMap)을 건너뜀")
    ap.add_argument("--no-site-data", action="store_true", help="data/hotels/<slug>.json(사이트용 데이터)을 만들지 않음")

def expand_platforms(spec):
    out = []
    for p in (x.strip() for x in spec.split(",")): out += PRESETS.get(p, [p])
    return [p for i, p in enumerate(out) if p and p not in out[:i]]

def open_ctx(p, headless=False):
    """브라우저를 자동 실행하고 로그인 쿠키를 .browser-profile에 보존한다."""
    opts = dict(headless=headless, locale="en-US", args=["--disable-blink-features=AutomationControlled"])
    try:
        return p.chromium.launch_persistent_context(".browser-profile", channel="chrome", **opts)
    except Exception:
        return p.chromium.launch_persistent_context(".browser-profile", **opts)

def dump(page, tag):
    try: page.screenshot(path=str(OUT / "debug" / f"{tag}.png")); (OUT / "debug" / f"{tag}.html").write_text(page.content(), encoding="utf-8")
    except Exception as e: print("  debug 저장 실패:", e)

is_affiliate = is_affiliate_url

def collect_one(page, url, a, affiliate_url=None):
    aff = affiliate_url or url
    if not is_affiliate_url(aff):
        print("추적 가능한 Expedia 제휴 링크가 없어 수집을 중단합니다.")
        return None
    (OUT / "debug").mkdir(parents=True, exist_ok=True); sources.DEBUG_DIR = OUT / "debug" if a.debug else None
    limit, ko_limit = (800, 600) if a.deep else (a.limit, a.ko_limit)
    info = resolve_expedia(page, url)
    print("Expedia:", {k: v for k, v in info.items() if k not in ("images", "final_url", "page_text")}, f"이미지 {len(info['images'])}장")
    if a.debug and (info["blocked"] or info["error"] or not info["rating"]): dump(page, "expedia")
    if info["blocked"]: print("  ! Expedia가 자동 접속을 차단했습니다. 호텔명은 URL에서 얻었으니 계속 진행하지만 평점/이미지는 비어 있습니다.")
    if not info["name"]: print("호텔명을 얻지 못해 건너뜁니다. out/debug/expedia.* 를 확인하세요."); return None
    ll = info.get("lat_lng")
    geo = (reverse_geo(*ll) or {}) if (ll and not a.no_nearby) else {}
    city = a.city or geo.get("city_en") or "Osaka"
    area = a.region or a.area or geo.get("region") or "오사카"
    cc = (a.country_code or geo.get("country_code") or "jp").lower()
    region_slug = a.region_slug or geo.get("region_slug") or "osaka"
    print(f"지역: {geo.get('country') or cc} / {area} ({region_slug}) / 검색용 도시명 {city}")
    ko = korean_name(info["name"])
    variants = lambda: [info["name"]] + ([ko] if ko else [])      # 한국어 이름을 얻으면 이후 검색에 같이 사용
    results, queue, reviews, plist = [], {}, [], expand_platforms(a.platforms)

    def take(r):                                                   # 후기 문장은 분석용으로만 모으고 JSON에는 남기지 않는다
        d = dict(r.__dict__)
        for is_ko, sc, tx in (d.pop("texts", []) or []): reviews.append({"source": d["platform"], "score10": sc, "text": tx, "ko": is_ko, "lang": lang_of(tx)})
        return d

    if "expedia" in plist and (info["rating"] or info["review_count"]):
        r = sample_expedia(page, info["final_url"], info["rating"], info["review_count"]); r.url = aff; results.append(take(r))
        print(f"[expedia] 전체 {r.rating_all}({r.count_all}) 한국인 {r.rating_kr}({r.count_kr}) | {r.note}")
    for key in [k for k in plist if k != "expedia"]:
        cfg = PLATFORMS.get(key)
        if not cfg: print(f"[{key}] 알 수 없는 플랫폼입니다."); continue
        if not a.ignore_health and health.should_skip(key): print(f"[{key}] 최근 연속 실패로 7일간 건너뜁니다. (--ignore-health로 강제 실행)"); continue
        def run():
            if "direct" in cfg: return cfg["direct"](page, info["name"], city, limit), key
            cands = candidates(page, key, variants())
            if not cands: return None, "search0"
            # 검색 결과 제목의 호텔명 일치만으로 채택하지 않는다. 동명이숙소 오수집 방지를 위해 페이지 본문에서 호텔명과 도시를 모두 검증한다.
            pick = verify_candidates(page, cands, info["name"], city_words=[city, area])
            if not pick:
                queue[key] = cands[:5]; return None, f"nomatch|{cands[0]['score']}|{cands[0]['title'][:60]}"
            return cfg["fetch"](page, pick["url"], limit), pick["title"]
        try:
            r, title = run()
            if r is None:
                if title == "search0": print(f"[{key}] 검색 결과 0건 (검색엔진 차단 또는 쿼리 문제)"); health.record(key, False)
                else: _, sc, t = title.split("|", 2); print(f"[{key}] 자동 매칭 실패(최고 {sc}): {t} → review_queue에 저장")
                continue
            empty = lambda x: x.rating_all is None and x.rating_kr is None and not x.texts
            if empty(r) and looks_blocked(page):
                print(f"[{key}] 봇 차단 화면으로 보입니다.")
                if a.pause_on_block and not a.headless:
                    input("  브라우저에서 확인/해결한 뒤 Enter를 누르면 한 번 더 시도합니다... "); r, title = run()
                    if r is None: continue
                else: print("  (우회 시도는 하지 않습니다. 접근 제한을 우회하지 않습니다. 반복되면 자동으로 제외됩니다.)")
            if not ko and HANGUL.search(title): ko = ko_from_title(title)                              # 한국어 호텔명 확보
            results.append(take(r)); health.record(key, not empty(r))
            print(f"[{key}] {title[:40]} | 전체 {r.rating_all}({r.count_all}) 한국인 {r.rating_kr}({r.count_kr}) | 후기 텍스트 {len(r.texts)}건 | {r.note}")
            if a.debug and empty(r): dump(page, key)
        except Exception as e:
            print(f"[{key}] 오류: {e}"); health.record(key, False)
            if a.debug: dump(page, key)

    if ko:
        print(f"  (한국어 후기) 카카오 검색 대상: {ko}", flush=True)
        kakao_items = kakao_reviews(ko, min(ko_limit, 200))
        reviews.extend(kakao_items)
        print(f"  (한국어 후기) 카카오 검색 결과: {len(kakao_items)}건 추가", flush=True)
    else:
        print("  (한국어 후기) 한국어 호텔명을 확인하지 못해 추가 검색을 건너뜁니다.", flush=True)
    print(f"  (LLM 번역) 번역 단계 진입: 수집 후기 {len(reviews)}건", flush=True)
    translation_stats = translate_reviews(reviews)
    classification_stats = classify_reviews(reviews, TOPIC_CATALOG)
    analysis = analyze(reviews, evidence=a.evidence)
    if analysis:
        for source in analysis["sources"]:
            platform = next((r for r in results if r.get("platform") == source["source"]), None)
            source["collected_texts"] = source["n"]
            source["total_reviews"] = (platform or {}).get("count_all")
        print(f"외국어 후기 번역: {translation_stats['translated']}건 완료" if translation_stats["enabled"] else "외국어 후기 번역: 비활성화")
        print(f"후기 감정 분류: {classification_stats['classified']}건 완료 / {classification_stats['failed']}건 미분류" if classification_stats["enabled"] else "후기 감정 분류: 모델 접속 설정이 없어 미실행")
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
    extra = {"analysis": analysis, "lat": ll[0] if ll else None, "lng": ll[1] if ll else None, "nations_source": (nat or {}).get("platform"),
             "area": area, "region": area, "region_slug": region_slug, "country_code": cc, "country": geo.get("country")}
    payload = {"info": info, "results": results, "review_queue": queue, "name_ko": ko, "summary_ko": summary, "affiliate_url": aff, **extra}
    (OUT / f"{info['slug'] or 'hotel'}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if not a.no_site_data:   # 사이트가 읽는 데이터: 커밋하면 Vercel에 반영된다
        site = pathlib.Path("..") / "data" / "hotels"; site.mkdir(parents=True, exist_ok=True)
        keep = ("platform", "url", "rating_all", "count_all", "rating_kr", "count_kr", "sample_all", "sample_n", "kr_basis")
        sd = {"slug": info["slug"], "name_en": info["name"], "name_ko": ko or info["name"], "affiliate_url": aff, "images": images, "summary_ko": summary,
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
            result = upload(a, aff, info, ko, results, summary, extra, queue=queue)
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




def upload(a, aff, info, ko, results, summary, extra, queue=None):
    from supabase_client import create_supabase_client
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
    an = extra.get("analysis") or {}
    published = a.publish or bool((pair and pair["sample_n"] >= 100) or an.get("n_used", 0) >= 50 or (an.get("overall") or {}).get("n", 0) >= 50)
    nat = pair or next((r for r in results if r.get("nations")), None)
    rows = sb.table("hotels").upsert({"slug": info["slug"], "name_ko": ko or info["name"], "name_en": info["name"], "affiliate_url": aff,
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
            if not a.dry_run and not a.no_site_data:
                from git_deploy import deploy_generated
                deploy_generated([result.get("info", {}).get("slug")])

            exit_code = collection_exit_code(result, dry_run=a.dry_run)
            if exit_code:
                print(
                    "수집 원본과 로컬 JSON은 저장했지만 Supabase 업로드가 완료되지 않아 "
                    "실패 종료 코드(1)를 반환합니다."
                )
                raise SystemExit(exit_code)
        finally:
            context.close()

if __name__ == "__main__": main()
