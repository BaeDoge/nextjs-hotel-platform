"""Analyze Korean and multilingual hotel reviews. Store aggregates and short, redacted evidence only; never persist full review bodies."""
import re
from collections import Counter

KO_RX, JA_RX = re.compile(r"[\uac00-\ud7a3]"), re.compile(r"[\u3040-\u30ff]")
SPLIT = re.compile(r"[.!?。\n~]+|(?<=[요다음죠])\s+|;\s*")

def lang_of(t):
    if KO_RX.search(t): return "ko"
    if JA_RX.search(t): return "ja"
    # Keep non-English scripts and accented Latin-language reviews out of English-only rules.
    if re.search(r"[\u00C0-\u024F\u0400-\u04FF\u0600-\u06FF\u0900-\u097F\u0E00-\u0E7F\u4E00-\u9FFF]", t):
        return "other"
    latin_markers = {"gracias", "habitacion", "desayuno", "ubicacion", "estacion", "bueno", "buena", "muy", "limpia", "limpio", "cerca", "lejos", "chambre", "propre", "accueil", "emplacement", "beaucoup", "merci", "tres", "zimmer", "nicht", "sehr", "guten", "fruehstueck", "camera", "molto", "ottimo", "colazione", "posizione", "pulito", "grazie", "quarto", "obrigado", "muito", "banheiro", "localizacao", "perto", "kamar", "sangat", "bersih", "sarapan", "lokasi", "pelayanan", "kamer", "ontbijt", "schoon", "vriendelijk", "bilik"}
    tokens = set(re.findall(r"[a-z]+", t.lower()))
    if tokens & latin_markers:
        return "other"
    return "en" if len(re.findall(r"[A-Za-z]", t)) >= 12 else "other"


def safe_excerpt(value):
    """Persist only a short PII-reduced fragment, never an entire review."""
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    text = re.sub(r"https?://\S+|www\.\S+", "[링크]", text, flags=re.I)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[이메일]", text)
    text = re.sub(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)", "[연락처]", text)
    text = re.sub(r"\b(?:room|booking|reservation|confirmation|passport)\s*(?:no\.?|number|#|:)?\s*[A-Z0-9-]{3,}\b", "[번호]", text, flags=re.I)
    text = re.sub(r"\b(?:mr|mrs|ms|miss|dr)\.?\s+[a-z]+(?:\s+[a-z]+)?", "[이름]", text, flags=re.I)
    text = re.sub(r"\b\d{5,}\b", "[번호]", text)
    text = re.sub(r"\s+", " ", text).strip()
    if re.search(r"\b(my name is|contact me|call me|email me|passport|reservation number|booking number)\b", text, re.I):
        return ""
    return text[:116].rstrip() + ("…" if len(text) > 116 else "")

# (key, 라벨, 언급 패턴, 부정 패턴, 긍정 패턴)  — 한국어/영어 패턴을 하나의 정규식에 함께 둔다
T = [
 ("noise", "방음·소음", r"방음|소음|시끄|조용|벽간|옆방|윗층|위층|공사|noise|noisy|quiet|soundproof|thin walls?|\bloud\b|could hear|can hear",
  r"방음.{0,6}(안|별로|약|최악|문제|엉망)|소음|시끄|벽.{0,3}얇|옆방.{0,8}(소리|들)|공사|조용.{0,2}지\s?않|noisy|\bnoise\b|thin walls?|\bloud\b|could hear|can hear|hear everything|not soundproof|not quiet",
  r"조용|방음.{0,6}(잘|좋|굿)|소음.{0,6}(없|적|거의 안)|quiet|soundproof|peaceful|no noise|slept well"),
 ("water", "수압·온수", r"수압|온수|샤워|물이|water pressure|hot water|cold water|shower",
  r"수압.{0,8}(약|낮|별로|안\s?좋|아쉽)|온수.{0,10}(안|없|늦|미지근|차갑|끊)|미지근|찬물|(low|weak|poor|bad) water pressure|water pressure.{0,14}(low|weak|poor|bad|issue)|no hot water|hot water.{0,18}(not|didn.t|never|took|cold|issue|problem)|cold shower|lukewarm",
  r"수압.{0,6}(좋|세|굿)|온수.{0,6}(잘|좋|콸콸)|(great|good|strong) (water )?pressure|hot water.{0,10}(great|good|plenty)|powerful shower"),
 ("parking", "주차", r"주차|parking|car park|rented a car|rental car",
  r"주차.{0,10}(어렵|불편|비싸|힘들|없|불가|좁|만차|협소)|parking.{0,18}(difficult|hard|expensive|no |limited|tight|narrow|full|pricey)|no parking",
  r"주차.{0,8}(편|쉽|넓|무료|가능)|(easy|free|convenient|ample) parking|parking.{0,12}(easy|free|available|convenient)"),
 ("elevator", "엘리베이터", r"엘리베이터|엘베|elevator|\blift\b|stairs|계단",
  r"엘리베이터.{0,6}(없|못)|엘베.{0,4}(없|느리|오래|기다)|엘리베이터.{0,10}(느리|오래|기다|좁)|계단|no (elevator|lift)|without (an? )?(elevator|lift)|(elevator|lift).{0,15}(slow|small|tiny|wait|long)|stairs",
  r"엘리베이터.{0,8}(빠르|편|있)|(fast|quick|convenient) (elevator|lift)"),
 ("bugs", "벌레·해충", r"벌레|바퀴|빈대|개미|모기|날파리|해충|cockroach|roach|bed ?bugs?|\bbugs?\b|\bants?\b|mosquito|insect|\bpests?\b",
  r"벌레|바퀴|빈대|개미|모기|날파리|해충|cockroach|roach|bed ?bugs?|\bbugs?\b|\bants?\b|mosquito|insect",
  r"(벌레|바퀴|빈대|개미|모기|날파리).{0,8}(없|안\s?나|못\s?봤)|no (bugs?|cockroach(es)?|insects?|bed ?bugs?)"),
 ("clean", "청결", r"깨끗|깔끔|청결|청소|위생|더럽|지저분|먼지|얼룩|머리카락|\bclean|dirty|stain|dust|spotless|hygien",
  r"더럽|지저분|먼지|얼룩|머리카락|청소.{0,6}(안|불량|엉망)|(깨끗|청결).{0,2}지\s?않|dirty|stain|dusty|not clean|unclean|hair (in|on)",
  r"깨끗|깔끔|청결|\bclean|spotless|tidy|immaculate"),
 ("mold", "곰팡이·습기", r"곰팡|mold|mould|musty",
  r"곰팡|mold|mould|musty",
  r"(?!)"),
 ("checkin", "체크인·체크아웃", r"체크인|체크아웃|check-?in|check-?out|early check|late check|프런트|프론트|front desk|reception|무인",
  r"(체크인|체크아웃).{0,10}(오래|늦|지연|대기|불편|까다|줄|기다|복잡|힘들)|check-?in.{0,18}(long|slow|wait|delay|queue|confus|difficult|complicated)|waited (a )?long|(long|huge) (line|queue)",
  r"체크인.{0,8}(빠르|편|쉽|무인|셀프|친절)|(quick|fast|easy|smooth|seamless|self) check-?in|check-?in.{0,12}(quick|fast|easy|smooth)"),
 ("luggage", "짐 보관", r"짐\s?(보관|맡)|캐리어.{0,6}(보관|맡)|luggage (storage|hold)|store (our |my )?luggage|left (our |my )?luggage|baggage",
  r"짐.{0,8}(보관|맡).{0,8}(안|불가|못|거절|유료)|luggage.{0,20}(not|refus|couldn.t|can.t|fee|charge)",
  r"짐.{0,8}(보관|맡).{0,8}(가능|잘|무료|편)|(stored|kept|held) (our |my )?(luggage|bags)|luggage (storage|hold).{0,10}(free|available|great)"),
 ("wifi", "와이파이", r"와이파이|wifi|wi-fi|인터넷",
  r"(와이파이|인터넷|wifi).{0,8}(느리|안\s?[되돼]|끊|불안|약)|wi-?fi.{0,14}(slow|bad|poor|unreliable|not work|weak|drop)",
  r"(와이파이|wifi).{0,6}(빠르|잘|좋)|(fast|good|great|strong|reliable) wi-?fi|wi-?fi.{0,10}(fast|good|great|strong)"),
 ("aircon", "냉난방", r"에어컨|난방|냉방|히터|air ?con|\ba/?c\b|heating|heater|too (hot|cold)",
  r"(에어컨|난방|냉방|히터).{0,8}(안\s?[되돼]|약|고장|시끄|춥|덥|조절)|air ?con.{0,18}(not|broken|weak|noisy|loud)|(heating|a/?c).{0,15}(not work|broken|weak|noisy)|too (hot|cold)",
  r"(에어컨|난방|냉방).{0,6}(잘|좋|빵빵|시원|따뜻)|air ?con.{0,10}(great|good|works well)"),
 ("bed", "침대·침구", r"침대|침구|매트리스|베개|이불|푹신|딱딱|\bbed\b|mattress|pillow|bedding|linen",
  r"(침대|매트리스|베개|이불).{0,8}(딱딱|불편|작|꺼|별로|얇)|딱딱|(bed|mattress|pillow).{0,14}(hard|uncomfortable|small|tiny|thin|lumpy)|uncomfortable bed",
  r"푹신|(침대|침구|베개|매트리스).{0,8}(편|좋|굿)|(comfortable|cozy|soft|great) (bed|mattress|pillows?|bedding)|bed.{0,12}(comfortable|comfy|great|good)|slept (well|great)"),
 ("bath", "욕실·대욕장", r"욕실|화장실|샤워|욕조|대욕장|온천|사우나|bathroom|bathtub|toilet|onsen|sauna",
  r"(욕실|화장실|샤워|욕조).{0,8}(좁|작|불편|낡|지저분|배수|막|냄새)|배수|(bathroom|shower|toilet).{0,14}(small|tiny|cramped|dirty|old|smell|clog|leak)|tiny bathroom|small bathroom|unit bath",
  r"대욕장.{0,6}(좋|넓|만족)|욕조.{0,6}(좋|넓|있)|(욕실|화장실).{0,6}(넓|깨끗|좋)|(spacious|clean|nice|great) bathroom|(bathtub|onsen|sauna).{0,10}(great|nice|loved|relax)"),
 ("room", "객실 크기", r"객실|룸\b|방이|방은|방도|방에|좁|넓|협소|비좁|공간|캐리어|room size|spacious|cramped|tiny|small room|roomy",
  r"(방|객실|룸).{0,6}(좁|작|협소|비좁)|좁(았|아|은|다)|협소|비좁|캐리어.{0,12}(펼|못|좁|둘)|(room|space).{0,12}(small|tiny|cramped|narrow)|tiny room|small room|cramped|no space",
  r"(방|객실|룸).{0,6}(넓|크|쾌적)|넓(었|어|은|다)|spacious|roomy|(large|big|good size|generous) room"),
 ("facility", "시설·노후", r"시설|낡|노후|오래된|리모델링|신축|새것|renovat|dated|worn|brand new|modern|outdated",
  r"낡|노후|오래된|연식|시설.{0,6}(별로|아쉽|부족)|dated|worn|old (and|hotel|building|room)|run.?down|shabby|outdated",
  r"신축|리모델링|새것|깔끔한 시설|brand new|newly (built|renovated|opened)|modern|renovated"),
 ("smell", "냄새·흡연", r"냄새|악취|담배|흡연|smell|odou?r|smok(e|ing|ers?)|musty",
  r"냄새|악취|담배|흡연|smell|odou?r|smok(e|ing)|musty",
  r"(냄새|악취|담배).{0,6}(없|안\s?나)|no smell|smell(ed)? (nice|good|great)|smoke-?free"),
 ("food", "조식·라운지", r"조식|아침\s?식사|뷔페|라운지|breakfast|buffet|lounge",
  r"(조식|뷔페|아침).{0,8}(별로|아쉽|부족|비싸|맛없|실망)|breakfast.{0,18}(poor|bad|limited|disappoint|overpriced|expensive|average|meh)",
  r"(조식|뷔페).{0,8}(맛있|좋|만족|다양|훌륭|푸짐)|(delicious|great|good|excellent|amazing) breakfast|breakfast.{0,14}(great|good|delicious|excellent|amazing|variety)"),
 ("staff", "직원·서비스", r"직원|친절|불친절|서비스|응대|한국어|\bstaff\b|service|friendly|rude|helpful",
  r"불친절|응대.{0,6}(별로|아쉽|불편)|무례|rude|unfriendly|unhelpful|poor service|bad service|ignored",
  r"친절|한국어.{0,6}(가능|잘|해)|friendly|helpful|\bkind\b|attentive|great service|excellent service"),
 ("location", "위치·교통", r"위치|역에서|역까지|역 앞|역과|역세권|접근성|교통|도보|지하철|환승|공항|리무진|location|station|\bwalk|subway|airport|metro",
  r"위치.{0,6}(별로|애매|불편|멀)|역.{0,6}(멀|애매)|도보.{0,6}(멀|힘들)|언덕|오르막|far from (the )?(station|center)|inconvenient location|long walk|uphill",
  r"위치.{0,6}(좋|최고|굿|편)|가깝|가까|도보.{0,6}(분|가능)|역세권|great location|perfect location|convenient|close to|steps from|minutes? (walk|from)"),
 ("around", "주변 편의", r"편의점|맛집|쇼핑|마트|드럭|돈키호테|식당|근처|주변|convenience store|supermarket|restaurants?|shopping|nearby|7-?eleven|lawson|family ?mart",
  r"(주변|근처).{0,6}(없|불편|한적|썰렁)|nothing (nearby|around)|few (restaurants|shops)",
  r"(주변|근처).{0,6}(많|편|맛집)|편의점.{0,6}(가깝|있|바로)|(lots|plenty) of (restaurants|shops)|convenience store.{0,12}(nearby|next|downstairs|close)|restaurants? nearby"),
 ("value", "가성비", r"가성비|가격|비싸|저렴|합리|요금|price|value|expensive|cheap|worth|overpriced|affordable",
  r"비싸|가성비.{0,4}(별로|아쉽|안)|(가격|요금).{0,6}(대비|비해).{0,6}(아쉽|별로|부족)|overpriced|expensive|not worth|poor value|pricey",
  r"가성비.{0,4}(좋|최고|굿|훌륭)|저렴|합리|good value|great value|worth|affordable|cheap"),
 ("amenity", "어메니티·비품", r"어메니티|비품|칫솔|샴푸|드라이기|슬리퍼|가습기|amenit|toiletr|shampoo|hair ?dryer|slippers|toothbrush|humidifier",
  r"어메니티.{0,6}(부족|없|아쉽)|(칫솔|슬리퍼|샴푸).{0,6}(없|부족)|no (toothbrush|slippers|shampoo|amenit)|lack of amenities",
  r"어메니티.{0,6}(좋|많|다양|훌륭)|(good|great|plenty of) amenit|free amenit"),
 ("laundry", "세탁", r"세탁|빨래|건조기|코인런드리|laundry|washing machine|dryer",
  r"(세탁|건조기).{0,6}(없|불편|비싸|부족|유료)|no (laundry|washer|dryer)",
  r"(세탁|건조기).{0,6}(있|편|무료|좋)|laundry (room|facilit)|free laundry"),
]
TOPICS = [(k, lb, re.compile(m, re.I), re.compile(n, re.I), re.compile(p, re.I)) for k, lb, m, n, p in T]
TOPIC_CATALOG = [{"key": k, "label": lb} for k, lb, *_ in T]
TRAVELERS = [("family", "가족·아이 동반", r"가족|아이|아기|유모차|애들|어린이|\bfamily\b|\bkids?\b|children|toddler"), ("couple", "커플·신혼", r"커플|연인|신혼|부부|couple|honeymoon|husband|wife"),
             ("solo", "혼행", r"혼자|혼행|1인|\bsolo\b|alone|by myself"), ("friends", "친구와 함께", r"친구|friends"), ("business", "출장", r"출장|business trip|\bbusiness\b"), ("parents", "부모님과 함께", r"부모님|어머니|아버지|엄마|아빠|my parents")]
TRAV = [(k, lb, re.compile(p, re.I)) for k, lb, p in TRAVELERS]

# 한국어 감정 어휘(만족도·키워드용). '불친절'이 '친절'로 잡히지 않게 긴 어근 우선.
POS = {"좋": "좋아요", "깨끗": "깨끗해요", "깔끔": "깔끔해요", "친절": "친절해요", "만족": "만족", "편리": "편리해요", "편하": "편해요", "편안": "편안해요", "훌륭": "훌륭해요", "추천": "추천", "최고": "최고",
       "넓": "넓어요", "조용": "조용해요", "가깝": "가까워요", "가까": "가까워요", "맛있": "맛있어요", "완벽": "완벽", "쾌적": "쾌적해요", "아늑": "아늑해요", "푹신": "푹신해요", "저렴": "저렴해요",
       "합리": "합리적", "신축": "신축", "예쁘": "예뻐요", "강추": "강추", "넉넉": "넉넉해요", "재방문": "재방문 의사"}
NEG = {"불친절": "불친절", "불편": "불편해요", "좁": "좁아요", "시끄": "시끄러워요", "더럽": "더러워요", "냄새": "냄새", "별로": "별로", "실망": "실망", "낡": "낡았어요", "노후": "노후", "비싸": "비싸요",
       "춥": "추워요", "덥": "더워요", "곰팡": "곰팡이", "벌레": "벌레", "소음": "소음", "최악": "최악", "후회": "후회", "아쉽": "아쉬워요", "아쉬": "아쉬워요", "불만": "불만", "딱딱": "딱딱해요",
       "지저분": "지저분", "부족": "부족", "협소": "협소", "비좁": "비좁아요", "답답": "답답해요", "느리": "느려요", "힘들": "힘들어요", "짜증": "짜증"}
STEMS = {**{k: (1, v) for k, v in POS.items()}, **{k: (-1, v) for k, v in NEG.items()}}
RX = re.compile("|".join(sorted(map(re.escape, STEMS), key=len, reverse=True)))
NEGATE = re.compile(r"^.{0,3}?(지\s?않|지는\s?않|지도\s?않|지\s?못|못했|못해|않았|않아|않은|않네|않다)")
EN_POS = re.compile(r"great|excellent|amazing|perfect|love|loved|comfortable|friendly|clean|convenient|recommend|wonderful|fantastic|good|nice|best|lovely|helpful", re.I)
EN_NEG = re.compile(r"terrible|awful|dirty|noisy|rude|worst|disappoint|uncomfortable|small|poor|bad|horrible|broken|smell|overpriced|never again", re.I)
SRC_LABEL = {"naver": "네이버 블로그·카페", "kakao": "다음 블로그·카페", "yeogi": "여기어때", "yanolja": "야놀자", "trip": "Trip.com", "agoda": "Agoda", "booking": "Booking.com",
             "google": "구글 지도", "expedia": "Expedia", "tripadvisor": "Tripadvisor"}

def kr_hits(s):
    out = []
    for m in RX.finditer(s):
        pol, word = STEMS[m.group(0)]
        out.append((-pol if NEGATE.match(s[m.end():m.end() + 8]) else pol, word, bool(NEGATE.match(s[m.end():m.end() + 8]))))
    return out

def label_score(s): return "pos" if s >= 8 else "neg" if s < 6 else "neu"
def pct(c, n): return round(100 * c / n) if n else 0

def decide(neg, pos, s):
    """부정/긍정 패턴이 모두 맞으면 더 긴 매치를 따른다 ('조용하지 않았다' → 부정, '소음이 없다' → 긍정)"""
    a, b = neg.search(s), pos.search(s)
    if a and b: return -1 if (a.end() - a.start()) >= (b.end() - b.start()) else 1
    return -1 if a else 1 if b else 0

def analyze(reviews, evidence=False):
    """Aggregate LLM-classified review sentiment and topic opinions."""
    if not reviews:
        return None

    langs, per = Counter(), {}
    topic = {k: Counter() for k, *_ in TOPICS}
    tsrc = {k: Counter() for k, *_ in TOPICS}
    all_topic_reviews = {k: Counter() for k, *_ in TOPICS}
    ko_topic_reviews = {k: Counter() for k, *_ in TOPICS}
    trav = {k: Counter() for k, *_ in TRAV}
    lab_ko, lab_all, kp, kn = Counter(), Counter(), Counter(), Counter()
    evidence_by_review_sentiment = {"positive": {}, "negative": {}, "mixed": {}}
    max_evidence = 10 if evidence else 6
    valid_sentiments = {"positive", "negative", "mixed", "neutral"}
    sentiment_code = {
        "positive": "pos",
        "negative": "neg",
        "mixed": "mixed",
        "neutral": "neutral",
    }
    topic_sentiments = {"positive": "pos", "negative": "neg", "mixed": "mixed"}
    topic_keys = {key for key, *_ in TOPICS}

    for r in reviews:
        raw_text = (r.get("text") or "")[:2000]
        lg = r.get("lang") or lang_of(raw_text)
        langs[lg] += 1
        ko = (lg == "ko") or bool(r.get("ko"))
        text = (r.get("analysis_text") or raw_text)[:2400]
        translated = bool(r.get("analysis_text"))
        low = text.lower()
        src = r.get("source", "?")
        source_counts = per.setdefault(src, Counter())
        source_counts["n"] += 1
        source_counts["ko"] += ko

        classification = r.get("classification") or {}
        sentiment = classification.get("sentiment")
        overall_code = sentiment_code.get(sentiment) if sentiment in valid_sentiments else None
        if overall_code:
            lab_all[overall_code] += 1
            if ko:
                lab_ko[overall_code] += 1

        # Keyword counts are descriptive only; they do not determine sentiment.
        if (lg == "ko" or translated) and ko:
            for part in (x for x in SPLIT.split(low) if x.strip()):
                for polarity, word, flipped in kr_hits(part):
                    if not flipped:
                        (kp if polarity > 0 else kn)[word] += 1

        for traveler_key, _label, rx in TRAV:
            if not rx.search(low):
                continue
            traveler = trav[traveler_key]
            traveler["n"] += 1
            if overall_code:
                traveler[overall_code] += 1

        grouped_topics = {}
        for item in classification.get("topics", []) if isinstance(classification, dict) else []:
            if not isinstance(item, dict):
                continue
            key = item.get("key")
            polarity = topic_sentiments.get(item.get("sentiment"))
            if key not in topic_keys or not polarity:
                continue
            grouped_topics.setdefault(key, {"polarities": set(), "evidence": []})
            grouped_topics[key]["polarities"].add(polarity)
            phrase = str(item.get("evidence") or "").strip()
            if phrase and phrase in text:
                grouped_topics[key]["evidence"].append(phrase)

        for key, item in grouped_topics.items():
            polarities = item["polarities"]
            # Duplicate topic rows in one model response still count as one review.
            if "mixed" in polarities or ({"pos", "neg"} <= polarities):
                polarity = "mixed"
            elif "neg" in polarities:
                polarity = "neg"
            else:
                polarity = "pos"

            counts = topic[key]
            counts["m"] += 1
            counts[polarity] += 1
            tsrc[key][src] += 1
            if ko:
                counts["km"] += 1
                counts[f"k{polarity}"] += 1

            all_topic_reviews[key]["mentions"] += 1
            if overall_code:
                all_topic_reviews[key][overall_code] += 1
            if ko:
                ko_topic_reviews[key]["mentions"] += 1
                if overall_code:
                    ko_topic_reviews[key][overall_code] += 1

            # Examples are grouped by the sentiment of the whole review, not a
            # single negative phrase inside an otherwise positive review.
            review_group = {
                "pos": "positive",
                "neg": "negative",
                "mixed": "mixed",
            }.get(overall_code)
            if review_group:
                target = evidence_by_review_sentiment[review_group].setdefault(key, [])
                for phrase in item["evidence"]:
                    excerpt = safe_excerpt(phrase)
                    if (
                        excerpt
                        and 12 <= len(excerpt) <= 117
                        and len(target) < max_evidence
                        and all(existing["text"] != excerpt for existing in target)
                    ):
                        target.append({
                            "src": src,
                            "lang": "ko" if ko else lg,
                            "translated": translated,
                            "text": excerpt,
                        })

    used_ko = sum(lab_ko.values())
    used_all = sum(lab_all.values())

    def percentages(counts, total):
        if not total:
            return None
        return {
            "satisfied": pct(counts["pos"], total),
            "mixed": pct(counts["mixed"], total),
            "neutral": pct(counts["neutral"], total),
            "dissatisfied": pct(counts["neg"], total),
        }

    satisfaction = percentages(lab_ko, used_ko)
    overall = percentages(lab_all, used_all)
    if overall:
        overall["n"] = used_all

    topics = []
    for key, label, *_ in TOPICS:
        counts = topic[key]
        if counts["m"] < 2:
            continue
        topics.append({
            "key": key,
            "label": label,
            "mentions": counts["m"],
            "pos": counts["pos"],
            "neg": counts["neg"],
            "mixed": counts["mixed"],
            "ko_mentions": counts["km"],
            "ko_pos": counts["kpos"],
            "ko_neg": counts["kneg"],
            "ko_mixed": counts["kmixed"],
            "review_mentions": all_topic_reviews[key]["mentions"],
            "review_pos": all_topic_reviews[key]["pos"],
            "review_neg": all_topic_reviews[key]["neg"],
            "review_mixed": all_topic_reviews[key]["mixed"],
            "ko_review_mentions": ko_topic_reviews[key]["mentions"],
            "ko_review_pos": ko_topic_reviews[key]["pos"],
            "ko_review_neg": ko_topic_reviews[key]["neg"],
            "ko_review_mixed": ko_topic_reviews[key]["mixed"],
            "sites": sum(1 for value in tsrc[key].values() if value >= 2),
        })

    out = {
        "classification_version": 2,
        "n": len(reviews),
        "n_used": used_ko,
        "n_classified": used_all,
        "langs": dict(langs),
        "satisfaction": satisfaction,
        "overall": overall,
        "sources": [
            {"source": source, "label": SRC_LABEL.get(source, source), "n": counts["n"], "ko": counts["ko"]}
            for source, counts in per.items()
        ],
        "topics": sorted(topics, key=lambda item: -item["mentions"]),
        "travelers": [
            {
                "key": key,
                "label": label,
                "n": trav[key]["n"],
                "satisfied": pct(
                    trav[key]["pos"],
                    trav[key]["pos"] + trav[key]["mixed"] + trav[key]["neutral"] + trav[key]["neg"],
                ) if (trav[key]["pos"] + trav[key]["mixed"] + trav[key]["neutral"] + trav[key]["neg"]) >= 5 else None,
            }
            for key, label, _ in TRAV
            if trav[key]["n"] >= 3
        ],
        "keywords": {
            "pos": [{"word": word, "count": count} for word, count in kp.most_common(12)],
            "neg": [{"word": word, "count": count} for word, count in kn.most_common(12)],
        },
    }

    if evidence_by_review_sentiment["negative"]:
        out["evidence"] = evidence_by_review_sentiment["negative"]
    if evidence_by_review_sentiment["positive"]:
        out["evidence_positive"] = evidence_by_review_sentiment["positive"]
    if evidence_by_review_sentiment["mixed"]:
        out["evidence_mixed"] = evidence_by_review_sentiment["mixed"]
    return out
