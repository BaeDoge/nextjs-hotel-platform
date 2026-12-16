"""Optional multilingual review translation via a local OpenAI-compatible OmniRoute endpoint.

Raw review text is sent only to the configured local endpoint and is never written
back to hotel JSON. The returned Korean translations are used in-memory for analysis.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from typing import Any


def _endpoint() -> str:
    return os.getenv("OMNIROUTE_BASE_URL", "").rstrip("/")


def enabled() -> bool:
    return bool(_endpoint() and os.getenv("OMNIROUTE_API_KEY"))


def _positive_int_env(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = (os.getenv(name) or str(default)).strip()
    try:
        value = int(raw)
    except ValueError:
        print(
            f"  (LLM 번역) {name} 값이 잘못되어 기본값 {default}을 사용합니다.",
            flush=True,
        )
        return default
    return min(max(value, minimum), maximum)


def _make_chunks(
    pending: list[tuple[int, dict[str, Any]]],
    *,
    batch_size: int,
    max_review_chars: int,
    max_batch_chars: int,
) -> list[list[tuple[int, dict[str, Any], str]]]:
    """Split by both review count and total prompt text size."""
    chunks: list[list[tuple[int, dict[str, Any], str]]] = []
    current: list[tuple[int, dict[str, Any], str]] = []
    current_chars = 0

    for index, review in pending:
        text = str(review.get("text") or "")[:max_review_chars]
        if current and (
            len(current) >= batch_size
            or current_chars + len(text) > max_batch_chars
        ):
            chunks.append(current)
            current = []
            current_chars = 0

        current.append((index, review, text))
        current_chars += len(text)

    if current:
        chunks.append(current)
    return chunks


def translate_reviews(
    reviews: list[dict[str, Any]],
    batch_size: int | None = None,
) -> dict[str, Any]:
    """Translate foreign-language reviews in bounded batches and report progress."""
    if not enabled():
        return {"enabled": False, "translated": 0, "failed": 0, "model": None}

    model = os.getenv("OMNIROUTE_MODEL", "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf")
    translate_english = (
        os.getenv("OMNIROUTE_TRANSLATE_EN", "true").strip().lower()
        not in {"0", "false", "no", "off"}
    )
    skipped_languages = ("ko", None) if translate_english else ("ko", "en", None)
    pending = [
        (index, review)
        for index, review in enumerate(reviews)
        if review.get("text") and review.get("lang") not in skipped_languages
    ]
    if not pending:
        print("  (LLM 번역) 번역할 외국어 후기가 없습니다.", flush=True)
        return {"enabled": True, "translated": 0, "failed": 0, "model": model}

    size = (
        max(1, batch_size)
        if batch_size is not None
        else _positive_int_env("OMNIROUTE_BATCH_SIZE", 4, minimum=1, maximum=12)
    )
    max_review_chars = _positive_int_env(
        "OMNIROUTE_REVIEW_MAX_CHARS", 1200, minimum=200, maximum=1800
    )
    max_batch_chars = _positive_int_env(
        "OMNIROUTE_BATCH_MAX_CHARS", 2400, minimum=400, maximum=12000
    )
    max_tokens = _positive_int_env(
        "OMNIROUTE_MAX_TOKENS", 3200, minimum=512, maximum=6000
    )
    chunks = _make_chunks(
        pending,
        batch_size=size,
        max_review_chars=max_review_chars,
        max_batch_chars=max_batch_chars,
    )

    timeout = _positive_int_env(
        "OMNIROUTE_TIMEOUT", 120, minimum=10, maximum=900
    )
    translated = 0
    failed = 0
    started = time.monotonic()
    print(
        f"  (LLM 번역) 시작: 외국어 후기 {len(pending)}건, {len(chunks)}개 묶음, "
        f"요청 제한 {timeout}초/묶음, 최대 {size}건·{max_batch_chars}자/묶음, "
        f"최대 {max_review_chars}자/후기, 출력 상한 {max_tokens}토큰",
        flush=True,
    )

    for batch_index, chunk in enumerate(chunks, start=1):
        items = [
            {"id": index, "text": text}
            for index, _review, text in chunk
        ]
        input_chars = sum(len(item["text"]) for item in items)
        # Allow enough output for a Korean translation plus JSON overhead,
        # without reserving the full maximum for every short batch.
        batch_max_tokens = min(
            max_tokens,
            max(800, int(input_chars * 1.7) + 400),
        )
        prompt = (
            "Translate each hotel guest review into natural Korean. Preserve meaning, "
            "negation, severity, named amenities and specific complaints. Redact guest names, "
            "email addresses, phone numbers, booking identifiers and room numbers as [개인정보]. "
            "Do not summarize, do not add facts. Translate every input id exactly once. "
            "Return ONLY JSON: "
            '{"items":[{"id":integer,"translation_ko":string}]}.\\nINPUT:\\n'
            + json.dumps(items, ensure_ascii=False)
        )
        body = json.dumps({
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a faithful multilingual hotel-review translator. Output valid JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": batch_max_tokens,
        }).encode("utf-8")
        request = urllib.request.Request(
            _endpoint() + "/chat/completions",
            data=body,
            method="POST",
            headers={
                "Authorization": "Bearer " + os.environ["OMNIROUTE_API_KEY"],
                "Content-Type": "application/json",
            },
        )

        batch_started = time.monotonic()
        print(
            f"  (LLM 번역) {batch_index}/{len(chunks)} 묶음 요청 중 "
            f"({len(chunk)}건, 입력 {input_chars}자, 출력 최대 {batch_max_tokens}토큰)...",
            flush=True,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            raw = payload["choices"][0]["message"]["content"].strip()
            if raw.startswith(chr(96) * 3):
                raw = raw.split("\\n", 1)[-1]
            if raw.endswith(chr(96) * 3):
                raw = raw[:-3].strip()
            parsed = json.loads(raw)
            mapped = {
                int(item["id"]): str(item["translation_ko"]).strip()
                for item in parsed.get("items", [])
                if isinstance(item, dict) and item.get("translation_ko")
            }
            batch_translated = 0
            batch_failed = 0
            for index, review, _text in chunk:
                value = mapped.get(index)
                if value:
                    review["analysis_text"] = value[:2400]
                    translated += 1
                    batch_translated += 1
                else:
                    failed += 1
                    batch_failed += 1
            elapsed = time.monotonic() - batch_started
            print(
                f"  (LLM 번역) {batch_index}/{len(chunks)} 묶음 완료: "
                f"{batch_translated}건 성공 / {batch_failed}건 실패 "
                f"({elapsed:.1f}초)",
                flush=True,
            )
        except Exception as exc:
            failed += len(chunk)
            elapsed = time.monotonic() - batch_started
            print(
                f"  (LLM 번역) {batch_index}/{len(chunks)} 묶음 실패: "
                f"{type(exc).__name__}: {str(exc)[:160]} "
                f"({elapsed:.1f}초, {len(chunk)}건 실패 처리)",
                flush=True,
            )

    print(
        f"  (LLM 번역) 종료: {translated}건 성공 / {failed}건 실패 "
        f"({time.monotonic() - started:.1f}초)",
        flush=True,
    )
    return {"enabled": True, "translated": translated, "failed": failed, "model": model}
