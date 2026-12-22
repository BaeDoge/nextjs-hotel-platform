"""East-Asian-width-aware tables for readable terminal output."""
from __future__ import annotations

import shutil
import unicodedata
from typing import Callable


def display_width(value: object) -> int:
    """Return terminal cell width; Hangul/CJK full-width characters count as two."""
    width = 0
    for char in str(value or ""):
        if unicodedata.combining(char) or unicodedata.category(char).startswith("C"):
            continue
        width += 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
    return width


def _fit(value: object, width: int, *, align: str = "left") -> str:
    text = str(value or "")
    if display_width(text) > width:
        suffix = "…"
        limit = max(0, width - display_width(suffix))
        kept: list[str] = []
        used = 0
        for char in text:
            char_width = 0 if unicodedata.combining(char) else (
                2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1
            )
            if used + char_width > limit:
                break
            kept.append(char)
            used += char_width
        text = "".join(kept) + suffix
    padding = max(0, width - display_width(text))
    return (" " * padding + text) if align == "right" else (text + " " * padding)


def _wrap(value: object, width: int) -> list[str]:
    words = str(value or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""

    def char_width(char: str) -> int:
        if unicodedata.combining(char):
            return 0
        return 2 if unicodedata.east_asian_width(char) in {"W", "F"} else 1

    for word in words:
        if display_width(word) > width:
            if current:
                lines.append(current)
                current = ""
            part = ""
            part_width = 0
            for char in word:
                cell = char_width(char)
                if part and part_width + cell > width:
                    lines.append(part)
                    part = ""
                    part_width = 0
                part += char
                part_width += cell
            if part:
                current = part
            continue

        candidate = f"{current} {word}" if current else word
        if current and display_width(candidate) > width:
            lines.append(current)
            current = word
        else:
            current = candidate

    if current or not lines:
        lines.append(current)
    return lines


def format_platform_table(
    attempts: list[dict],
    label_for: Callable[[str], str] | None = None,
    *,
    terminal_width: int | None = None,
) -> str:
    """Format platform attempts as a wrapped table aligned for Korean Windows terminals."""
    label_for = label_for or (lambda value: value)
    columns = terminal_width or shutil.get_terminal_size(fallback=(120, 24)).columns
    columns = max(80, min(columns, 160))

    widths = [14, 16, 10, 10, max(18, min(56, columns - 74))]
    headers = ["플랫폼", "상태", "공식 후기", "수집 본문", "비고"]
    labels = {
        "review_success": "수집 성공",
        "few_reviews": "표본 부족",
        "rating_only": "평점만",
        "no_data": "자료 없음",
        "no_rating": "평점 없음",
        "search0": "검색 결과 없음",
        "match_failed": "매칭 실패",
        "health_skip": "일시 제외",
        "blocked": "접근 제한",
        "page_accessible": "페이지 접근 확인",
        "login_required": "로그인 필요",
        "search_blocked": "검색엔진 차단",
        "retry_failed": "재시도 실패",
        "error": "오류",
        "unknown": "미등록",
    }

    def render_row(cells: list[str]) -> str:
        rendered = []
        for index, (cell, width) in enumerate(zip(cells, widths)):
            rendered.append(_fit(cell, width, align="right" if index in {2, 3} else "left"))
        return "| " + " | ".join(rendered) + " |"

    border = "+-" + "-+-".join("-" * width for width in widths) + "-+"
    lines = ["[플랫폼 수집 결과]", border, render_row(headers), border]
    for item in attempts:
        platform = label_for(str(item.get("platform") or ""))
        status_key = str(item.get("status") or "")
        status = labels.get(status_key, status_key or "-")
        note = item.get("note") or item.get("title") or "-"
        wrapped = _wrap(note, widths[4])
        for line_index, note_line in enumerate(wrapped):
            if line_index == 0:
                cells = [
                    platform,
                    status,
                    f"{int(item.get('review_count') or 0):,}",
                    f"{int(item.get('collected_texts') or 0):,}",
                    note_line,
                ]
            else:
                cells = ["", "", "", "", note_line]
            lines.append(render_row(cells))
    lines.append(border)
    return "\n".join(lines)
