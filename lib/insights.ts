import type { Hotel, Topic, ReviewExample } from "./data";

export type Tone = "good" | "warn" | "info";

export const PLATFORM_NAME: Record<string, string> = { expedia: "Expedia", booking: "Booking.com", trip: "Trip.com", agoda: "Agoda", tripadvisor: "Tripadvisor", klook: "Klook",
  rakuten: "Rakuten Travel", jalan: "Jalan", ikyu: "Ikyu", myrealtrip: "마이리얼트립", google: "Google", yeogi: "여기어때", yanolja: "야놀자", triple: "트리플", hotelpass: "호텔패스", interpark: "인터파크" };
export const pname = (p: string) => PLATFORM_NAME[p] ?? p;
export const satisfaction = (h: Hotel) => (h.analysis?.classification_version === 2 && h.analysis.satisfaction && (h.analysis.n_used ?? 0) >= 20 ? h.analysis.satisfaction : null);
export const topicsOf = (h: Hotel): Topic[] => h.analysis?.classification_version === 2 ? (h.analysis.topics ?? h.analysis.aspects ?? []) : [];
export const fmtDate = (d?: string | null) => (d ? d.replace(/-/g, ".") : null);

// 한국인이 예약 전에 자주 확인하는 항목 (Expedia 숙소 페이지에 표시된 정보 기준, '있어요'로 확인된 것만 보여준다)
// 숙소라면 당연히 있을 법한 기본 편의시설은 제외하고, 예약 결정에 차이를 만드는 정보만 노출한다.
export const CHECKLIST = [
  { key: "korean_staff", label: "한국어 응대", icon: "language" },
  { key: "front24", label: "24시간 프런트", icon: "clock" },
  { key: "luggage", label: "짐 보관", icon: "luggage" },
  { key: "washer", label: "세탁 시설", icon: "washer" },
  { key: "nosmoking", label: "금연 시설", icon: "ban" },
  { key: "fridge", label: "객실 냉장고", icon: "fridge" },
] as const;

export const GOOD_LINE: Record<string, string> = {
  location: "역이 가깝고 이동이 편하다는 후기가 많아요", clean: "깨끗하다는 후기가 많아요", room: "객실이 넓다는 후기가 있어요", bed: "침구가 편하다는 후기가 많아요",
  bath: "욕실·대욕장이 만족스럽다는 후기가 많아요", noise: "조용하다는 후기가 많아요", staff: "직원 응대가 좋다는 후기가 많아요", food: "조식·라운지가 만족스럽다는 후기가 많아요",
  facility: "시설이 깔끔하다는 후기가 많아요", value: "가격 대비 만족스럽다는 후기가 많아요", smell: "냄새 걱정이 적다는 후기가 있어요", around: "주변에 편의점·식당이 많아 편하다는 후기가 많아요",
  water: "수압·온수가 만족스럽다는 후기가 많아요", parking: "주차가 편하다는 후기가 있어요", elevator: "엘리베이터가 편하다는 후기가 있어요", bugs: "벌레 걱정이 없었다는 후기가 있어요",
  checkin: "체크인이 빠르고 편하다는 후기가 많아요", luggage: "짐 보관이 편하다는 후기가 있어요", wifi: "와이파이가 빠르다는 후기가 많아요", aircon: "냉난방이 잘 된다는 후기가 많아요",
  amenity: "어메니티가 충실하다는 후기가 많아요", laundry: "세탁 시설을 편하게 쓸 수 있다는 후기가 있어요",
};
export const BAD_LINE: Record<string, string> = {
  location: "위치·이동이 불편하다는 후기가 있어요", clean: "청결이 아쉽다는 후기가 있어요", room: "객실이 좁다는 후기가 많아요. 큰 캐리어나 3인 이상이면 객실 크기를 확인하세요", bed: "침대가 불편하다는 후기가 있어요",
  bath: "욕실이 불편하다는 후기가 있어요", noise: "방음이 약하고 소음이 있다는 후기가 있어요. 조용한 객실(고층·안쪽)을 요청해 보세요", staff: "응대가 아쉽다는 후기가 있어요", food: "조식·라운지가 아쉽다는 후기가 있어요",
  facility: "시설이 낡았다는 후기가 있어요", value: "가격 대비 아쉽다는 후기가 있어요", smell: "냄새·흡연 관련 언급이 있어요", around: "주변이 불편하다는 후기가 있어요",
  water: "수압이 약하거나 온수가 늦다는 후기가 있어요", parking: "주차가 어렵거나 불편하다는 후기가 있어요. 렌터카라면 주차 가능 여부와 요금을 미리 확인하세요",
  elevator: "엘리베이터가 없거나 느리다는 후기가 있어요. 짐이 많다면 층수를 확인하세요", bugs: "벌레가 나왔다는 후기가 있어요. 입실 후 침구·바닥을 확인하세요", checkin: "체크인 대기·절차가 불편하다는 후기가 있어요",
  luggage: "짐 보관이 어렵다는 후기가 있어요", wifi: "와이파이가 불안정하다는 후기가 있어요", aircon: "냉난방이 약하거나 소음이 있다는 후기가 있어요", amenity: "비품이 부족하다는 후기가 있어요", laundry: "세탁 시설이 불편하다는 후기가 있어요",
};
export const CORE = ["noise", "water", "parking", "elevator", "bugs", "clean", "checkin", "luggage", "wifi", "aircon", "bed", "smell"] as const;
export const TOPIC_LABEL: Record<string, string> = { noise: "방음·소음", water: "수압·온수", parking: "주차", elevator: "엘리베이터", bugs: "벌레·해충", clean: "청결", checkin: "체크인", luggage: "짐 보관", wifi: "와이파이", aircon: "냉난방", bed: "침대·침구", smell: "냄새·흡연" };

export function verdictOf(h: Hotel): { tone: Tone; label: string } | undefined {
  const s = satisfaction(h);
  if (!s || (h.analysis?.n_used ?? 0) < 30) return undefined;
  return s.satisfied >= 80 ? { tone: "good", label: "한국인 추천" } : s.satisfied < 60 ? { tone: "warn", label: "확인 필요" } : { tone: "info", label: "무난해요" };
}

export function topAspects(h: Hotel): { praise: Topic[]; gripe: Topic[]; mixed: Topic[] } {
  const a = topicsOf(h).map(koreanTopic);
  return {
    praise: [...a].filter((x) => x.pos >= 3 && x.neg === 0 && (x.mixed ?? 0) === 0).sort((p, q) => q.pos - p.pos).slice(0, 3),
    gripe: [...a].filter((x) => x.neg >= 3 && x.pos === 0 && (x.mixed ?? 0) === 0 && x.neg / Math.max(1, x.mentions) >= 0.15).sort((p, q) => q.neg - p.neg).slice(0, 3),
    mixed: [...a].filter((x) => (x.mixed ?? 0) > 0 || (x.pos > 0 && x.neg > 0)).sort((p, q) => (q.pos + q.neg + (q.mixed ?? 0)) - (p.pos + p.neg + (p.mixed ?? 0))).slice(0, 3),
  };
}

type ReviewExcerpt = ReviewExample;
export type TopicInsight = {
  key: string;
  label: string;
  mentions: number;
  pos: number;
  neg: number;
  mixed: number;
  posPct: number;
  negPct: number;
  mixedPct: number;
  status: "good" | "mixed" | "warn";
  mode: "sentiment" | "incident";
  positiveEvidence: ReviewExcerpt[];
  negativeEvidence: ReviewExcerpt[];
  mixedEvidence: ReviewExcerpt[];
  reviewMentions?: number;
  reviewPos?: number;
  reviewNeg?: number;
  reviewMixed?: number;
  incidentCount?: number;
  incidentRate?: number;
  incidentIsReviewCount?: boolean;
  baseReviews?: number;
};

function koreanTopic(t: Topic): Topic {
  return { ...t, mentions: t.ko_mentions ?? t.mentions, pos: t.ko_pos ?? t.pos, neg: t.ko_neg ?? t.neg, mixed: t.ko_mixed ?? t.mixed ?? 0 };
}

// 일반 품질 항목과 문제 발생형 항목은 서로 다른 기준으로 보여준다.
export const INCIDENT_TOPICS = new Set([
  "smell", "bugs", "mold", "smoking", "safety", "theft", "harassment", "fire", "leak",
]);

export function topicInsights(h: Hotel): TopicInsight[] {
  const baseReviews = Math.max(0, h.analysis?.n_used ?? 0);
  const koreanExamples = (items: ReviewExcerpt[] | undefined) =>
    (items ?? []).filter((item) => !item.lang || item.lang === "ko").slice(0, 10);
  const all = topicsOf(h).map(koreanTopic).filter((t) => t.mentions >= 3);
  const sentiment = all
    .filter((t) => !INCIDENT_TOPICS.has(t.key) && t.pos + t.neg + (t.mixed ?? 0) >= 3)
    .map((t) => {
      const opinions = t.pos + t.neg + (t.mixed ?? 0);
      const posPct = opinions ? Math.round((t.pos / opinions) * 100) : 0;
      const negPct = opinions ? Math.round((t.neg / opinions) * 100) : 0;
      const mixedPct = Math.max(0, 100 - posPct - negPct);
      return {
        key: t.key, label: t.label, mentions: t.mentions, pos: t.pos, neg: t.neg,
        posPct, negPct, mixedPct, mixed: t.mixed ?? 0,
        status: ((t.mixed ?? 0) > 0 || (t.pos > 0 && t.neg > 0) ? "mixed" : t.pos > 0 ? "good" : "warn") as TopicInsight["status"],
        mode: "sentiment" as const,
        baseReviews,
        reviewMentions: t.ko_review_mentions ?? t.mentions,
        reviewPos: t.ko_review_pos ?? t.pos,
        reviewNeg: t.ko_review_neg ?? t.neg,
        reviewMixed: t.ko_review_mixed ?? 0,
        positiveEvidence: koreanExamples(h.analysis?.evidence_positive?.[t.key]),
        negativeEvidence: koreanExamples(h.analysis?.evidence?.[t.key]),
        mixedEvidence: koreanExamples(h.analysis?.evidence_mixed?.[t.key]),
      };
    })
    .sort((a, b) => b.mentions - a.mentions)
    .slice(0, 6);

  const incidents = all
    .filter((t) => INCIDENT_TOPICS.has(t.key) && t.neg > 0)
    .map((t) => {
      const reviewCount = t.ko_review_neg;
      const incidentCount = reviewCount ?? t.neg;
      const rate = baseReviews ? (incidentCount / baseReviews) * 100 : 0;
      return {
        key: t.key, label: t.label, mentions: t.mentions, pos: 0, neg: incidentCount, mixed: 0,
        posPct: 0, negPct: 100, mixedPct: 0, status: "warn" as const, mode: "incident" as const,
        positiveEvidence: [],
        negativeEvidence: koreanExamples(h.analysis?.evidence?.[t.key]),
        reviewMentions: t.ko_review_mentions ?? incidentCount,
        reviewPos: 0,
        reviewNeg: incidentCount,
        reviewMixed: 0,
        mixedEvidence: koreanExamples(h.analysis?.evidence_mixed?.[t.key]),
        incidentCount,
        incidentRate: rate,
        incidentIsReviewCount: reviewCount != null,
        baseReviews,
      };
    })
    .sort((a, b) => b.incidentCount - a.incidentCount);

  return [...sentiment, ...incidents];
}

export type PrebookFaq = { q: string; a: string };

// FAQ는 비율을 반복하지 않고, 집계에서 확인된 내용을 실제 예약·입실 전 행동으로 연결한다.
export function prebookFaq(h: Hotel): PrebookFaq[] {
  const topics = topicsOf(h).map(koreanTopic);
  const faq: PrebookFaq[] = [];
  const facility = topics.find((t) => t.key === "facility" && t.neg >= 3);
  if (facility) {
    faq.push({
      q: "객실 상태를 예약 전에 확인해야 할까요?",
      a: "시설 상태와 노후도에 관한 의견이 확인돼요. 객실 타입이나 동에 따라 차이가 있을 수 있으니 예약 화면의 객실 사진과 최근 리뉴얼 여부를 확인하는 편이 좋아요.",
    });
  }
  const smell = topics.find((t) => t.key === "smell" && t.neg > 0);
  if (smell) {
    faq.push({
      q: "냄새·흡연 관련해 확인할 점이 있나요?",
      a: "일부 한국인 후기에서 냄새나 흡연 관련 불편이 언급됐어요. 예약 단계에서 금연 객실을 요청하고, 입실 직후 객실 상태를 확인해 문제가 있으면 바로 프런트에 알려주세요.",
    });
  }
  const bugs = topics.find((t) => t.key === "bugs" && t.neg > 0);
  if (bugs) {
    faq.push({
      q: "벌레·해충 관련해 확인할 점이 있나요?",
      a: "일부 한국인 후기에서 벌레 관련 불편이 언급됐어요. 입실 직후 침구와 바닥, 욕실 주변을 확인하고 문제가 있으면 사진을 남겨 프런트에 객실 점검이나 변경을 요청하세요.",
    });
  }
  const mold = topics.find((t) => t.key === "mold" && t.neg > 0);
  if (mold) {
    faq.push({
      q: "곰팡이나 습기 문제가 걱정되나요?",
      a: "일부 후기에서 곰팡이·습기 관련 불편이 언급됐어요. 객실 사진과 최근 리뉴얼 정보를 확인하고, 입실 후 냄새나 결로가 심하면 바로 객실 변경 가능 여부를 문의하세요.",
    });
  }
  if (h.facts?.checkin || h.facts?.checkout) {
    faq.push({
      q: "체크인과 체크아웃은 몇 시인가요?",
      a: `체크인은 ${h.facts.checkin ?? "숙소에 확인 필요"}, 체크아웃은 ${h.facts.checkout ?? "숙소에 확인 필요"}예요. 이른 도착이나 늦은 출발이 필요하면 사전에 가능 여부를 문의하세요.`,
    });
  }
  return faq.slice(0, 4);
}

// 숙박 핵심 체크: 후기에 3번 이상 나온 항목만 상태를 보여주고, 안 나온 항목은 따로 모아서 알려준다
export function coreTopics(h: Hotel): { shown: (Topic & { status: "good" | "mixed" | "warn" })[]; unknown: string[] } {
  const by = new Map(topicsOf(h).map((t) => [t.key, koreanTopic(t)]));
  const shown = CORE.map((k) => by.get(k)).filter((t): t is Topic => !!t && t.mentions >= 3)
    .map((t) => ({ ...t, status: (t.pos >= 2 * t.neg && t.pos >= 2 ? "good" : t.neg >= 2 && t.neg >= t.pos ? "warn" : "mixed") as "good" | "mixed" | "warn" }));
  return { shown, unknown: CORE.filter((k) => !by.get(k) || (by.get(k)?.mentions ?? 0) < 3).map((k) => TOPIC_LABEL[k]) };
}

// 단점 사전 고지: 부정 언급이 눈에 띄는 항목 TOP3
export function issuesOf(h: Hotel) {
  const ev = h.analysis?.evidence ?? {};
  return topicsOf(h).map(koreanTopic).filter((t) => t.neg >= 3 && t.neg / Math.max(1, t.mentions) >= 0.15).sort((a, b) => b.neg - a.neg).slice(0, 3)
    .map((t) => ({ key: t.key, label: t.label, neg: t.neg, share: Math.round((t.neg / t.mentions) * 100), ko: t.neg, line: BAD_LINE[t.key] ?? "", evidence: ev[t.key] ?? [] }));
}

// 한국인과 해외 투숙객이 다르게 느낀 항목
export function koVsOverseas(h: Hotel): string[] {
  const out: { d: number; s: string }[] = [];
  for (const t of topicsOf(h)) {
    const km = t.ko_mentions ?? 0, om = t.mentions - km;
    if (km < 5 || om < 5) continue;
    const kn = (t.ko_neg ?? 0) / km, on = (t.neg - (t.ko_neg ?? 0)) / om, d = kn - on;
    if (Math.abs(d) >= 0.2) out.push({ d: Math.abs(d), s: d > 0 ? `한국인은 '${t.label}'에 더 아쉬워했어요 (한국인 부정 ${Math.round(kn * 100)}% · 해외 투숙객 ${Math.round(on * 100)}%)` : `한국인은 '${t.label}'에 더 만족했어요 (한국인 부정 ${Math.round(kn * 100)}% · 해외 투숙객 ${Math.round(on * 100)}%)` });
  }
  return out.sort((a, b) => b.d - a.d).slice(0, 3).map((x) => x.s);
}

// 주변 환경 해석 (OpenStreetMap 기준)
export function surroundings(h: Hotel): string[] {
  const n = h.facts?.nearby, out: string[] = [];
  if (!n) return out;
  const s = n.stations?.[0];
  if (s) out.push(s.walk_min <= 5 ? `${s.name}역이 도보 ${s.walk_min}분으로 가까워요` : s.walk_min <= 10 ? `${s.name}역까지 도보 약 ${s.walk_min}분이에요` : `가까운 ${s.name}역도 도보 ${s.walk_min}분이라 이동 수단을 생각해 두세요`);
  const c = n.counts ?? {};
  if ((c.convenience ?? 0) >= 3) out.push(`400m 안에 편의점이 ${c.convenience}곳 있어요`); else if ((c.convenience ?? 0) === 0) out.push("가까운 편의점이 적어요(400m 안 0곳)");
  if ((c.bar ?? 0) >= 6) out.push(`150m 안에 술집이 ${c.bar}곳 있어 밤에 소란스러울 수 있어요`); else if ((c.bar ?? 0) <= 1 && (c.restaurant ?? 0) >= 5) out.push("주변 술집이 적어 비교적 조용한 편이에요");
  return out;
}
