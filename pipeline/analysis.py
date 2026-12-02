"""한국인 후기 텍스트 분석: 만족/보통/불만족 비율, 항목별(위치·청결 등) 평가, 핵심 키워드.
키워드 사전 기반이라 결과는 '경향'이다. 원문은 저장하지 않고 집계만 남긴다."""
import re
from collections import Counter

ASPECTS = [
    ("location", "위치·교통", r"위치|교통|접근성|가깝|가까|도보|지하철|환승|역세권|공항|리무진|역에서|역까지|역과|역 앞|근처|인근"),
    ("clean", "청결", r"깨끗|깔끔|청결|청소|위생|더럽|지저분|먼지|곰팡|얼룩|머리카락"),
    ("room", "객실·크기", r"객실|룸 |방이|방은|방도|방에|좁|넓|협소|비좁|공간|캐리어"),
    ("bed", "침대·수면", r"침대|침구|베개|이불|매트리스|푹신|딱딱|숙면"),
    ("bath", "욕실·대욕장", r"욕실|화장실|샤워|욕조|수압|대욕장|온천|사우나|목욕"),
    ("noise", "소음·방음", r"소음|시끄|방음|조용|벽간|옆방|공사"),
    ("staff", "직원·서비스", r"직원|친절|불친절|서비스|응대|프런트|프론트|체크인|체크아웃|한국어"),
    ("food", "조식·라운지", r"조식|아침 ?식사|뷔페|라운지|간식|야식|오차즈케|커피|음료"),
    ("facility", "시설·노후", r"시설|낡|노후|오래된|리모델링|신축|새것|에어컨|난방|엘리베이터|와이파이|wifi|냉장고|세탁|코인"),
    ("value", "가성비·가격", r"가성비|가격|비싸|저렴|합리|요금"),
    ("smell", "냄새·흡연", r"냄새|담배|흡연|악취"),
    ("around", "주변 편의", r"편의점|맛집|쇼핑|마트|상점|번화가|식당|백화점|드럭|돈키호테"),
]
POS = {"좋": "좋아요", "깨끗": "깨끗해요", "깔끔": "깔끔해요", "친절": "친절해요", "만족": "만족", "편리": "편리해요", "편하": "편해요", "편안": "편안해요", "훌륭": "훌륭해요",
       "추천": "추천", "최고": "최고", "넓": "넓어요", "조용": "조용해요", "가깝": "가까워요", "가까": "가까워요", "맛있": "맛있어요", "완벽": "완벽", "쾌적": "쾌적해요",
       "아늑": "아늑해요", "푹신": "푹신해요", "저렴": "저렴해요", "합리": "합리적", "신축": "신축", "예쁘": "예뻐요", "강추": "강추", "넉넉": "넉넉해요", "재방문": "재방문 의사"}
NEG = {"불친절": "불친절", "불편": "불편해요", "좁": "좁아요", "시끄": "시끄러워요", "더럽": "더러워요", "냄새": "냄새", "별로": "별로", "실망": "실망", "낡": "낡았어요", "노후": "노후",
       "비싸": "비싸요", "춥": "추워요", "덥": "더워요", "곰팡": "곰팡이", "벌레": "벌레", "소음": "소음", "최악": "최악", "후회": "후회", "아쉽": "아쉬워요", "아쉬": "아쉬워요",
       "불만": "불만", "딱딱": "딱딱해요", "지저분": "지저분", "부족": "부족", "협소": "협소", "비좁": "비좁아요", "답답": "답답해요", "느리": "느려요", "힘들": "힘들어요", "짜증": "짜증"}
STEMS = {**{k: (1, v) for k, v in POS.items()}, **{k: (-1, v) for k, v in NEG.items()}}
RX = re.compile("|".join(sorted(map(re.escape, STEMS), key=len, reverse=True)))     # 긴 어근 우선: '불친절'이 '친절'로 잘못 잡히지 않게
NEGATE = re.compile(r"^.{0,3}?(지\s?않|지는\s?않|지도\s?않|지\s?못|못했|못해|않았|않아|않은|않네|않다)")
SPLIT = re.compile(r"[.!?。\n~]+|(?<=[요다음죠])\s+")
ASP = [(k, label, re.compile(p)) for k, label, p in ASPECTS]
SRC_LABEL = {"naver": "네이버 블로그·카페", "yeogi": "여기어때", "yanolja": "야놀자", "trip": "Trip.com(한국어)", "agoda": "Agoda", "booking": "Booking.com"}

def hits(sentence):
    out = []
    for m in RX.finditer(sentence):
        pol, word = STEMS[m.group(0)]
        flipped = bool(NEGATE.match(sentence[m.end():m.end() + 8]))
        out.append((-pol if flipped else pol, word, flipped))
    return out

def label_score(s): return "pos" if s >= 8 else "neg" if s < 6 else "neu"

def analyze(reviews):
    """reviews: [{source, score10(없으면 None), text}] → 집계 dict (후기가 없으면 None)"""
    if not reviews: return None
    asp = {k: [0, 0, 0] for k, _, _ in ASP}                     # 언급, 긍정, 부정
    asp_src = {k: Counter() for k, _, _ in ASP}                # 항목별로 언급이 나온 사이트별 건수
    kp, kn, lab, per = Counter(), Counter(), Counter(), {}
    for r in reviews:
        sents = [s for s in SPLIT.split((r.get("text") or "")[:1500].lower()) if s.strip()]
        rows = [(s, hits(s)) for s in sents]
        pol = sum(x[0] for _, h in rows for x in h)
        has_hit = any(h for _, h in rows)
        if r.get("score10") is not None: l = label_score(r["score10"])
        elif pol > 0: l = "pos"
        elif pol < 0: l = "neg"
        elif has_hit: l = "neu"
        else: l = None                                             # 감정 단서가 없는 문장은 만족도 계산에서 제외
        for s, h in rows:
            p = sum(x[0] for x in h)
            for k, _, rx in ASP:
                if rx.search(s):
                    asp[k][0] += 1; asp_src[k][r.get("source", "?")] += 1
                    if p > 0: asp[k][1] += 1
                    elif p < 0: asp[k][2] += 1
            for sg, w, flipped in h:
                if not flipped: (kp if sg > 0 else kn)[w] += 1
        if l:
            lab[l] += 1; e = per.setdefault(r.get("source", "?"), Counter()); e[l] += 1; e["n"] += 1
    used = sum(lab.values())
    if not used: return {"n": len(reviews), "n_used": 0, "sources": [], "satisfaction": None, "aspects": [], "keywords": {"pos": [], "neg": []}}
    sat, dis = round(100 * lab["pos"] / used), round(100 * lab["neg"] / used)
    floor = max(3, round(used * 0.03))
    aspects = [{"key": k, "label": lb, "mentions": asp[k][0], "pos": asp[k][1], "neg": asp[k][2], "sites": sum(1 for v in asp_src[k].values() if v >= 2)} for k, lb, _ in ASP if asp[k][0] >= floor]
    return {"n": len(reviews), "n_used": used,
            "sources": [{"source": s, "label": SRC_LABEL.get(s, s), "n": c["n"], "pos": c["pos"], "neu": c["neu"], "neg": c["neg"]} for s, c in per.items()],
            "satisfaction": {"satisfied": sat, "neutral": 100 - sat - dis, "dissatisfied": dis},
            "aspects": sorted(aspects, key=lambda a: -a["mentions"])[:8],
            "keywords": {"pos": [{"word": w, "count": c} for w, c in kp.most_common(12)], "neg": [{"word": w, "count": c} for w, c in kn.most_common(12)]}}
