"""여러 후기 수집기에서 공통으로 사용하는 텍스트 정리 함수."""
from __future__ import annotations

import html
import re

GENERIC = {
    "호텔", "오사카", "도쿄", "교토", "후쿠오카", "나고야",
    "삿포로", "오키나와", "우메다", "난바", "신사이바시",
    "도톤보리", "리조트", "앤", "&", "by",
}
AD = re.compile(r"원고료|협찬|체험단|제공받|소정의|광고")


def core_tokens(name_ko: str | None) -> list[str]:
    tokens = [
        token
        for token in re.findall(r"[가-힣A-Za-z0-9]+", name_ko or "")
        if len(token) >= 2
    ]
    return [token for token in tokens if token not in GENERIC] or tokens


def strip_tags(value: str | None) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()
