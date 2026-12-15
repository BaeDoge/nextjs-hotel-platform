"""Optional multilingual review translation via a local OpenAI-compatible OmniRoute endpoint.

Raw review text is sent only to the configured local endpoint and is never written
back to hotel JSON. The returned Korean translations are used in-memory for analysis.
"""
import json
import os
import re
import urllib.request
from typing import Any

def _endpoint() -> str:
    return os.getenv("OMNIROUTE_BASE_URL", "").rstrip("/")

def enabled() -> bool:
    return bool(_endpoint() and os.getenv("OMNIROUTE_API_KEY"))

def translate_reviews(reviews: list[dict[str, Any]], batch_size: int = 12) -> dict[str, Any]:
    """Attach analysis_text to non-Korean reviews; return safe aggregate diagnostics."""
    if not enabled():
        return {"enabled": False, "translated": 0, "failed": 0, "model": None}
    model = os.getenv("OMNIROUTE_MODEL", "Qwen3.6-35B-A3B-UD-Q4_K_M.gguf")
    translate_english = os.getenv("OMNIROUTE_TRANSLATE_EN", "true").strip().lower() not in {"0", "false", "no", "off"}
    skipped_languages = ("ko", None) if translate_english else ("ko", "en", None)
    pending = [(i, r) for i, r in enumerate(reviews)
               if r.get("text") and r.get("lang") not in skipped_languages]
    translated = failed = 0
    for start in range(0, len(pending), max(1, batch_size)):
        chunk = pending[start:start + max(1, batch_size)]
        items = [{"id": i, "text": (r.get("text") or "")[:1800]} for i, r in chunk]
        prompt = (
            "Translate each hotel guest review into natural Korean. Preserve meaning, "
            "negation, severity, named amenities and specific complaints. Redact guest names, email addresses, phone numbers, booking identifiers and room numbers as [개인정보]. Do not summarize, "
            "do not add facts. Return ONLY JSON: {\"items\":[{\"id\":integer,"
            "\"translation_ko\":string}]}.\nINPUT:\n" + json.dumps(items, ensure_ascii=False)
        )
        body = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a faithful multilingual hotel-review translator. Output valid JSON only."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 6000,
        }).encode("utf-8")
        req = urllib.request.Request(
            _endpoint() + "/chat/completions", data=body, method="POST",
            headers={"Authorization": "Bearer " + os.environ["OMNIROUTE_API_KEY"],
                     "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=int(os.getenv("OMNIROUTE_TIMEOUT", "120"))) as response:
                payload = json.loads(response.read().decode("utf-8"))
            raw = payload["choices"][0]["message"]["content"].strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1]
            if raw.endswith("```"):
                raw = raw[:-3].strip()
            parsed = json.loads(raw)
            mapped = {int(x["id"]): str(x["translation_ko"]).strip()
                      for x in parsed.get("items", [])
                      if isinstance(x, dict) and x.get("translation_ko")}
            for i, review in chunk:
                value = mapped.get(i)
                if value:
                    review["analysis_text"] = value[:2400]
                    translated += 1
                else:
                    failed += 1
        except Exception:
            failed += len(chunk)
    return {"enabled": True, "translated": translated, "failed": failed, "model": model}
