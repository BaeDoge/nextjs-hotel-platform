"""수집 결과 → 사이트에 올릴 한국어 소개 문장 (템플릿 기반: 수치만 사용하므로 환각 없음)"""
NAME = {"expedia": "Expedia", "booking": "Booking.com", "trip": "Trip.com", "agoda": "Agoda", "tripadvisor": "Tripadvisor", "klook": "Klook",
        "rakuten": "Rakuten Travel", "jalan": "Jalan", "myrealtrip": "마이리얼트립", "google": "Google", "yeogi": "여기어때", "yanolja": "야놀자"}
KOREAN_PLATFORMS = ("yeogi", "yanolja", "myrealtrip")

def make_summary(results: list[dict]) -> str:
    rated = [r for r in results if r.get("rating_all") or r.get("rating_kr")]
    glob = sorted((r["rating_all"], r["platform"]) for r in rated if r.get("rating_all"))
    out = []
    if len(rated) >= 2: out.append(f"{len(rated)}개 플랫폼의 평점을 모았어요.")
    if len(glob) >= 2:
        (lo, lp), (hi, hp) = glob[0], glob[-1]
        out.append(f"전 세계 투숙객 평점은 {NAME.get(lp, lp)} {lo:.1f}점부터 {NAME.get(hp, hp)} {hi:.1f}점까지예요.")
    pair = max((r for r in results if r.get("rating_all") and r.get("rating_kr") and r.get("count_kr", 0) >= 20), key=lambda r: r["count_kr"], default=None)
    if pair:
        d = round(pair["rating_kr"] - pair["rating_all"], 1)
        out.append(f"{NAME.get(pair['platform'], pair['platform'])}에서 한국인 후기 {pair['count_kr']}건의 평균은 {pair['rating_kr']:.1f}점으로, 전체 {pair['rating_all']:.1f}점보다 "
                   + ("높아요." if d > 0 else "낮아요." if d < 0 else "같아요."))
    for r in results:
        if r["platform"] in KOREAN_PLATFORMS and r.get("rating_kr"):
            out.append(f"{NAME[r['platform']]} 투숙객 평점은 {r['rating_kr']:.1f}점({r['count_kr']:,}건)이에요.")
    return " ".join(out) or "평점 데이터를 수집하고 있어요."
