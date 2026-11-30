"""Expedia 숙소 페이지 텍스트에서 한국인이 자주 확인하는 정보를 뽑는다. 페이지 구조가 바뀌면 이 정규식만 고치면 된다.
없는 정보는 False가 아니라 '미확인'(키 없음)으로 둔다: 페이지에 안 보인다고 숙소에 없다는 뜻은 아니기 때문이다."""
import re

AMENITIES = {
    "breakfast": r"\bbreakfast\b", "bathtub": r"bathtub|soaking tub|bath tub", "washer": r"washing machine|\blaundry\b|\bwasher\b",
    "nosmoking": r"non-?smoking|smoke-?free", "front24": r"24-hour front desk|24-hour reception|24 hour front desk", "luggage": r"luggage storage|baggage storage|luggage drop",
    "wifi": r"free wi-?fi|free internet|complimentary wi-?fi", "aircon": r"air conditioning|air-conditioned", "elevator": r"\belevator\b|\blift\b", "fridge": r"refrigerator|mini-?fridge|minibar",
}
DIST = re.compile(r"(\d+(?:\.\d+)?\s?(?:km|mi|m|miles?)\b|\d+\s?min(?:ute)?s?(?:\s?walk)?)", re.I)
TIME = r"(\d{1,2}(?::\d{2})?\s?(?:am|pm)|\d{1,2}:\d{2})"

def _stations(lines):
    out, seen = [], set()
    for i, ln in enumerate(lines):
        s = ln.strip()
        if not re.search(r"\b(?:Station|Airport|Stn)\b", s) or len(s) > 90: continue
        m = DIST.search(s)
        name = DIST.sub("", s).strip(" -–—:·|()")
        if not m and i + 1 < len(lines): m = DIST.search(lines[i + 1])
        if m and name and name.lower() not in seen:
            seen.add(name.lower()); out.append({"name": name, "detail": m.group(1)})
        if len(out) >= 5: break
    return out

def extract_facts(text: str) -> dict:
    t, low = text or "", (text or "").lower()
    am = {k: True for k, pat in AMENITIES.items() if re.search(pat, low)}
    m = re.search(r"languages? spoken[:\s]*([^\n]{3,120})", t, re.I)
    if m: am["korean_staff"] = "korean" in m.group(1).lower()      # 지원 언어 목록이 있을 때만 판단
    ci = re.search(r"check-?in[^\n]{0,40}?" + TIME, low)
    co = re.search(r"check-?out[^\n]{0,40}?" + TIME, low)
    st = re.search(r"\b([1-5])(?:\.0)?[- ]star\b", low[:6000])
    return {"amenities": am, "stations": _stations(t.splitlines()), "checkin": ci and ci.group(1), "checkout": co and co.group(1), "stars": int(st.group(1)) if st else None}
