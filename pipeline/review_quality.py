"""Cross-platform review extraction quality gate."""
from __future__ import annotations

from typing import Any

MIN_PUBLISHED_REVIEWS = 20
MIN_TEXT_REVIEWS_PER_PLATFORM = 20
MIN_SUCCESSFUL_PLATFORMS = 3
MIN_COVERAGE_PERCENT = 50.0
MIN_TOTAL_TEXT_REVIEWS = 100

PLATFORM_LABELS = {
    "expedia": "Expedia", "accor": "ALL Accor", "booking": "Booking.com",
    "trip": "Trip.com", "agoda": "Agoda", "tripadvisor": "Tripadvisor",
    "klook": "Klook", "ikyu": "Ikyu", "google": "Google Maps",
    "yeogi": "여기어때", "yanolja": "NOL", "rakuten": "Rakuten",
    "myrealtrip": "마이리얼트립", "triple": "트리플",
    "hotelpass": "호텔패스", "interpark": "인터파크", "jalan": "Jalan",
}


def platform_label(platform: str) -> str:
    return PLATFORM_LABELS.get(platform, platform)


def _as_int(value: Any) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def evaluate_review_quality(
    results: list[dict[str, Any]],
    platform_text_counts: dict[str, int],
) -> dict[str, Any]:
    """Evaluate text-review coverage across matched pages with >=20 published reviews.

    A missing search result is deliberately not counted as a zero-review platform:
    it is shown as unresolved separately, because it does not prove no listing exists.
    """
    eligible: list[dict[str, Any]] = []
    seen: set[str] = set()
    for result in results:
        platform = str(result.get("platform") or "")
        if not platform or platform in seen:
            continue
        seen.add(platform)
        published_count = max(
            _as_int(result.get("count_all")),
            _as_int(result.get("count_kr")),
            _as_int(result.get("sample_n")),
        )
        if published_count < MIN_PUBLISHED_REVIEWS:
            continue
        collected = _as_int(platform_text_counts.get(platform))
        eligible.append({
            "platform": platform,
            "label": platform_label(platform),
            "published_reviews": published_count,
            "collected_text_reviews": collected,
            "successful": collected >= MIN_TEXT_REVIEWS_PER_PLATFORM,
        })

    eligible_count = len(eligible)
    successful_count = sum(item["successful"] for item in eligible)
    total_collected = sum(item["collected_text_reviews"] for item in eligible)
    coverage = successful_count / eligible_count * 100.0 if eligible_count else 0.0
    reasons: list[str] = []
    if eligible_count < MIN_SUCCESSFUL_PLATFORMS:
        reasons.append(
            f"리뷰가 20건 이상인 매칭 플랫폼이 {eligible_count}개로 최소 "
            f"{MIN_SUCCESSFUL_PLATFORMS}개보다 적습니다."
        )
    if successful_count < MIN_SUCCESSFUL_PLATFORMS:
        reasons.append(
            f"후기 본문을 20건 이상 확보한 플랫폼이 {successful_count}개로 최소 "
            f"{MIN_SUCCESSFUL_PLATFORMS}개보다 적습니다."
        )
    if coverage < MIN_COVERAGE_PERCENT:
        reasons.append(
            f"플랫폼 수집 성공률 {coverage:.1f}%가 기준 "
            f"{MIN_COVERAGE_PERCENT:.0f}%에 미달합니다."
        )
    if total_collected < MIN_TOTAL_TEXT_REVIEWS:
        reasons.append(
            f"전체 후기 본문 {total_collected}건이 최소 "
            f"{MIN_TOTAL_TEXT_REVIEWS}건보다 적습니다."
        )

    return {
        "passed": not reasons,
        "status": "passed" if not reasons else "failed",
        "eligible_platforms": eligible_count,
        "successful_platforms": successful_count,
        "coverage_percent": round(coverage, 1),
        "total_collected_reviews": total_collected,
        "platforms": eligible,
        "thresholds": {
            "minimum_published_reviews_per_platform": MIN_PUBLISHED_REVIEWS,
            "minimum_collected_texts_per_platform": MIN_TEXT_REVIEWS_PER_PLATFORM,
            "minimum_successful_platforms": MIN_SUCCESSFUL_PLATFORMS,
            "minimum_coverage_percent": MIN_COVERAGE_PERCENT,
            "minimum_total_text_reviews": MIN_TOTAL_TEXT_REVIEWS,
        },
        "reasons": reasons,
    }
