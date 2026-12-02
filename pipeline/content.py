"""수집 결과 → 사이트에 올릴 한국어 소개 문장 (템플릿 기반: 수치만 사용하므로 환각 없음)"""
NAME = {"expedia": "Expedia", "booking": "Booking.com", "trip": "Trip.com", "agoda": "Agoda", "tripadvisor": "Tripadvisor", "klook": "Klook",
        "rakuten": "Rakuten Travel", "jalan": "Jalan", "ikyu": "Ikyu", "myrealtrip": "마이리얼트립", "google": "Google", "yeogi": "여기어때", "yanolja": "야놀자"}
KOREAN_PLATFORMS = ("yeogi", "yanolja", "myrealtrip")

def make_summary(results: list[dict], analysis=None) -> str:
    rated = [r for r in results if r.get("rating_all") or r.get("rating_kr")]
    glob = sorted((r["rating_all"], r["platform"]) for r in rated if r.get("rating_all"))
    out = []
    if len(rated) >= 2: out.append(f"{len(rated)}개 플랫폼의 평점을 모았어요.")
    if len(glob) >= 2:
        (lo, lp), (hi, hp) = glob[0], glob[-1]
        out.append(f"전 세계 투숙객 평점은 {NAME.get(lp, lp)} {lo:.1f}점부터 {NAME.get(hp, hp)} {hi:.1f}점까지예요.")
    for r in sorted((r for r in results if r.get("sample_all") and r.get("rating_kr") and r.get("count_kr", 0) >= 20), key=lambda r: -r["count_kr"])[:2]:
        d = round(r["rating_kr"] - r["sample_all"], 1)
        out.append(f"{NAME.get(r['platform'], r['platform'])}에서 한국인 후기 {r['count_kr']}건의 평균은 {r['rating_kr']:.1f}점으로, 같은 표본의 전체 평균 {r['sample_all']:.1f}점보다 "
                   + ("높아요." if d > 0 else "낮아요." if d < 0 else "같아요."))
    for r in results:
        if r["platform"] in KOREAN_PLATFORMS and r.get("rating_kr"):
            out.append(f"{NAME[r['platform']]} 투숙객 평점은 {r['rating_kr']:.1f}점({r['count_kr']:,}건)이에요.")
    sat = (analysis or {}).get("satisfaction")
    if sat and analysis["n_used"] >= 10:
        head = [f"한국인 후기 {analysis['n_used']}건을 분석했더니 {sat['satisfied']}%가 만족했어요."]
        asp = analysis.get("aspects", [])
        best, worst = max(asp, key=lambda x: x["pos"], default=None), max(asp, key=lambda x: x["neg"], default=None)
        if best and best["pos"] >= 3: head.append(f"칭찬이 가장 많은 항목은 '{best['label']}'이에요.")
        if worst and worst["neg"] >= 3: head.append(f"아쉬운 점으로는 '{worst['label']}' 관련 언급이 많아요.")
        out = head + out
    return " ".join(out) or "평점 데이터를 수집하고 있어요."
