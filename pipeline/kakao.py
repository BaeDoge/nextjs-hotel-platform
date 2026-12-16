"""다음(카카오) 검색 API로 블로그·카페 후기 문장을 모은다 (선택, 보조 출처).
KAKAO_REST_API_KEY가 없으면 검색을 건너뛴다.
"""
from __future__ import annotations

import json
import math
import os
import urllib.parse
import urllib.request

from net import ctx
from review_text import AD, core_tokens, strip_tags


def _positive_int_env(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = (os.getenv(name) or str(default)).strip()
    try:
        value = int(raw)
    except ValueError:
        print(f"  (카카오) {name} 값이 잘못되어 기본값 {default}을 사용합니다.", flush=True)
        return default
    return min(max(value, minimum), maximum)


def kakao_reviews(name_ko: str, limit: int = 200) -> list[dict]:
    """Fetch a bounded number of Kakao blog/cafe review snippets.

    At the default settings this makes at most four requests (two pages for
    each search kind), with a ten-second timeout per request. Progress is
    printed before and after each call so the pipeline never appears idle.
    """
    key = (os.getenv("KAKAO_REST_API_KEY") or "").strip()
    if not key:
        print("  (카카오) API 키가 없어 한국어 후기 검색을 건너뜁니다.", flush=True)
        return []

    max_pages = _positive_int_env("KAKAO_MAX_PAGES", 2, minimum=1, maximum=4)
    timeout = _positive_int_env("KAKAO_TIMEOUT", 10, minimum=3, maximum=30)
    toks = core_tokens(name_ko)
    need = max(1, math.ceil(len(toks) / 2))
    out: list[dict] = []
    seen: set[str] = set()
    total_pages = 0
    print(
        f"  (카카오) 한국어 후기 검색 시작: 블로그/카페, 최대 {max_pages}페이지씩 "
        f"(요청 제한 {timeout}초)",
        flush=True,
    )

    for kind, label in (("blog", "블로그"), ("cafe", "카페")):
        if len(out) >= limit:
            break
        for page in range(1, max_pages + 1):
            if len(out) >= limit:
                break
            url = (
                f"https://dapi.kakao.com/v2/search/{kind}?"
                f"query={urllib.parse.quote(name_ko + ' 후기')}"
                f"&size=50&page={page}&sort=accuracy"
            )
            request = urllib.request.Request(
                url,
                headers={"Authorization": f"KakaoAK {key}"},
            )
            total_pages += 1
            print(
                f"  (카카오) {label} 검색 {page}/{max_pages}페이지 요청 중...",
                flush=True,
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout, context=ctx()) as response:
                    data = json.load(response)
            except Exception as exc:
                print(
                    f"  (카카오) {label} {page}페이지 실패: "
                    f"{type(exc).__name__}: {str(exc)[:120]}",
                    flush=True,
                )
                break

            documents = data.get("documents", [])
            before = len(out)
            for item in documents:
                text = (
                    f"{strip_tags(item.get('title'))}. "
                    f"{strip_tags(item.get('contents'))}"
                )
                item_url = item.get("url")
                if (
                    not item_url
                    or item_url in seen
                    or AD.search(text)
                    or sum(token in text for token in toks) < need
                ):
                    continue
                seen.add(item_url)
                out.append({
                    "source": "kakao",
                    "score10": None,
                    "text": text,
                    "ko": True,
                })
                if len(out) >= limit:
                    break

            print(
                f"  (카카오) {label} {page}페이지 응답 {len(documents)}건, "
                f"유효 후기 누적 {len(out)}건 (+{len(out) - before})",
                flush=True,
            )
            if data.get("meta", {}).get("is_end", True):
                break

    print(
        f"  (카카오) 검색 종료: 요청 {total_pages}회, 유효 후기 {len(out)}건",
        flush=True,
    )
    return out[:limit]
