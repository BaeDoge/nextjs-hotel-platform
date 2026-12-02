"""플랫폼 서킷브레이커: 어떤 플랫폼이 연속으로 실패(차단/구조 변경)하면 일정 기간 자동으로 건너뛴다.
성공하면 바로 초기화된다. --ignore-health로 무시할 수 있다."""
import json, pathlib, time

P = pathlib.Path("out") / "platform_health.json"
LIMIT, COOLDOWN = 3, 7 * 86400

def _load():
    try: return json.loads(P.read_text(encoding="utf-8"))
    except Exception: return {}

def should_skip(key):
    h = _load().get(key)
    return bool(h and h.get("fails", 0) >= LIMIT and time.time() - h.get("last", 0) < COOLDOWN)

def record(key, ok):
    h = _load(); e = h.setdefault(key, {"fails": 0, "last": 0})
    e["fails"] = 0 if ok else e["fails"] + 1; e["last"] = time.time()
    P.parent.mkdir(exist_ok=True); P.write_text(json.dumps(h, indent=1), encoding="utf-8")
