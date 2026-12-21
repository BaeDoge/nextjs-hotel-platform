"""플랫폼별 접근 상태. 명시적인 차단만 임시 제외하고 그 외 오류는 진단 이력으로 남긴다."""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any

P = pathlib.Path("out") / "platform_health.json"
COOLDOWN = 7 * 86400
LEGACY_LIMIT = 3


def _load() -> dict[str, Any]:
    try:
        data = json.loads(P.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save(data: dict[str, Any]) -> None:
    P.parent.mkdir(parents=True, exist_ok=True)
    P.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def inspect(key: str) -> dict[str, Any]:
    """Return a copy of the latest local health record for one platform."""
    return dict(_load().get(key) or {})


def should_skip(key: str) -> bool:
    entry = inspect(key)
    now = time.time()
    blocked_until = float(entry.get("blocked_until") or 0)
    if entry.get("state") == "blocked" and blocked_until > now:
        return True

    # Compatibility with health files written by versions before reason-aware states.
    # A diagnostic run bypasses this check and can clear the record after a real page visit.
    if not entry.get("state") and entry.get("fails", 0) >= LEGACY_LIMIT:
        return now - float(entry.get("last") or 0) < COOLDOWN
    return False


def record_accessible(key: str, reason: str = "page_loaded") -> None:
    """A real platform page was reached without a block/challenge response."""
    data = _load()
    entry = data.setdefault(key, {})
    now = time.time()
    entry.update({
        "state": "accessible",
        "last_status": "accessible",
        "last_reason": str(reason)[:240],
        "last_check": now,
        "fails": 0,
        "errors": 0,
        "blocked_until": 0,
    })
    _save(data)


def record_blocked(
    key: str,
    reason: str,
    *,
    status_code: int | None = None,
    cooldown: int = COOLDOWN,
) -> None:
    """Immediately quarantine a platform after a confirmed anti-bot/HTTP block."""
    data = _load()
    entry = data.setdefault(key, {})
    now = time.time()
    entry.update({
        "state": "blocked",
        "last_status": "blocked",
        "last_reason": str(reason)[:240],
        "last_check": now,
        "blocked_until": now + max(0, int(cooldown)),
        "fails": int(entry.get("fails") or 0) + 1,
    })
    if status_code is not None:
        entry["http_status"] = int(status_code)
    _save(data)


def record_error(key: str, reason: str, *, status: str = "error") -> None:
    """Record an inconclusive/network/parser error without disabling the platform."""
    data = _load()
    entry = data.setdefault(key, {})
    entry.update({
        "state": entry.get("state") if entry.get("state") == "blocked" else "unknown",
        "last_status": str(status)[:80],
        "last_reason": str(reason)[:240],
        "last_check": time.time(),
        "errors": int(entry.get("errors") or 0) + 1,
    })
    _save(data)


def record(key: str, ok: bool) -> None:
    """Backward-compatible wrapper for older callers."""
    if ok:
        record_accessible(key)
    else:
        record_error(key, "legacy_failure")
