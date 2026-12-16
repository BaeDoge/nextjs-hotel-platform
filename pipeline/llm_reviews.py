"""Optional multilingual review translation via a local OpenAI-compatible OmniRoute endpoint.

Raw review text is sent only to the configured local endpoint and is never written
back to hotel JSON. The returned Korean translations are used in-memory for analysis.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from typing import Any


def _endpoint() -> str:
    return os.getenv("OMNIROUTE_BASE_URL", "").rstrip("/")


def enabled() -> bool:
    return bool(_endpoint() and os.getenv("OMNIROUTE_API_KEY"))


def translate_reviews(
    reviews: list[dict[str, Any]],
    batch_size: int = 12,
) -> dict[str, Any]:
    """Translate non-Korean reviews and report progress for every request batch."""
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

    size = max(1, batch_size)
    chunks = [
        pending[start:start + size]
        for start in range(0, len(pending), size)
    ]
    try:
        timeout = max(1, int(os.getenv("OMNIROUTE_TIMEOUT", "120")))
    except ValueError:
        timeout = 120
        print(
            "  (LLM 번역) OMNIROUTE_TIMEOUT 값이 잘못되어 기본값 120초를 사용합니다.",
            flush=True,
        )

    translated = 0
    failed = 0
    started = time.monotonic()
    print(
        f"  (LLM 번역) 시작: 외국어 후기 {len(pending)}건, "
        f"{len(chunks)}개 묶음, 요청 제한 {timeout}초/묶음",
        flush=True,
    )

    for batch_index, chunk in enumerate(chunks, start=1):
        items = [
            {"id": index, "text": (review.get("text") or "")[:1800]}
            for index, review in chunk
        ]
        prompt = (
            "Translate each hotel guest review into natural Korean. Preserve meaning, "
            "negation, severity, named amenities and specific complaints. Redact guest names, "
            "email addresses, phone numbers, booking identifiers and room numbers as [개인정보]. "
            "Do not summarize, do not add facts. Return ONLY JSON: "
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
            "max_tokens": 6000,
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
            f"({len(chunk)}건)...",
            flush=True,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            raw = payload["choices"][0]["message"]["content"].strip()
            if raw.startswith("```"):
                raw = raw.split("
", 1)[-1]
            if raw.endswith("```"):
                raw = raw[:-3].strip()
            parsed = json.loads(raw)
            mapped = {
                int(item["id"]): str(item["translation_ko"]).strip()
                for item in parsed.get("items", [])
                if isinstance(item, dict) and item.get("translation_ko")
            }
            batch_translated = 0
            batch_failed = 0
            for index, review in chunk:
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
