import type { Hotel } from "./data";

export type Tone = "good" | "warn" | "info";
export type Insight = { tone: Tone; icon: string; title: string; body: string };
export type Trust = { score: number; level: "높음" | "보통" | "낮음"; reasons: string[] };

export const PLATFORM_NAME: Record<string, string> = { expedia: "Expedia", booking: "Booking.com", trip: "Trip.com", agoda: "Agoda", tripadvisor: "Tripadvisor", klook: "Klook",
  rakuten: "Rakuten Travel", jalan: "Jalan", ikyu: "Ikyu", myrealtrip: "마이리얼트립", google: "Google", yeogi: "여기어때", yanolja: "야놀자" };
export const pname = (p: string) => PLATFORM_NAME[p] ?? p;
const CO: Record<string, string> = { Japan: "일본", China: "중국", Taiwan: "대만", "Hong Kong": "홍콩", "United States": "미국", Australia: "호주", "South Korea": "한국", Thailand: "태국",
  Singapore: "싱가포르", Malaysia: "말레이시아", Philippines: "필리핀", "United Kingdom": "영국", Canada: "캐나다", Vietnam: "베트남", France: "프랑스", Germany: "독일", Indonesia: "인도네시아" };
export const koCountry = (c: string) => CO[c] ?? c;
export const isKr = (c: string) => ["South Korea", "Korea", "Korea, Republic of", "Republic of Korea", "대한민국", "한국"].includes(c);
export const gapOf = (h: Hotel): number | null => (h.rating_kr > 0 && h.rating_all > 0 ? +(h.rating_kr - h.rating_all).toFixed(1) : null);

// 한국인이 예약 전에 자주 확인하는 항목 (Expedia 숙소 페이지에 표시된 정보 기준)
export const CHECKLIST = [
  { key: "korean_staff", label: "한국어 응대", icon: "language" }, { key: "breakfast", label: "조식", icon: "coffee" },
  { key: "bathtub", label: "욕조", icon: "bath" }, { key: "washer", label: "세탁", icon: "washer" },
  { key: "nosmoking", label: "금연", icon: "ban" }, { key: "front24", label: "24시간 프런트", icon: "clock" },
  { key: "luggage", label: "짐 보관", icon: "luggage" }, { key: "wifi", label: "무료 Wi-Fi", icon: "wifi" },
  { key: "aircon", label: "에어컨", icon: "snow" }, { key: "elevator", label: "엘리베이터", icon: "elevator" }, { key: "fridge", label: "냉장고", icon: "fridge" },
] as const;

const f1 = (n: number) => n.toFixed(1);

export function buildInsights(h: Hotel): { verdict: { tone: Tone; label: string }; insights: Insight[]; trust: Trust } {
  const pr = h.platforms ?? [];
  const ins: Insight[] = [];
  let pts = 0, hasKr = false;

  const pair = pr.filter((p) => p.rating_kr && p.sample_all && (p.count_kr ?? 0) >= 20).sort((a, b) => (b.count_kr ?? 0) - (a.count_kr ?? 0))[0];
  if (pair) {
    hasKr = true;
    const k = Number(pair.rating_kr), a = Number(pair.sample_all), g = k - a, body = `${pname(pair.platform)}의 같은 표본에서 한국인 ${f1(k)}점, 전체 ${f1(a)}점이에요.`;
    if (g >= 0.3) { pts += 2; ins.push({ tone: "good", icon: "sparkle", title: "한국인이 더 후하게 평가했어요", body }); }
    else if (g <= -0.3) { pts -= 2; ins.push({ tone: "warn", icon: "alert", title: "한국인이 더 엄격하게 평가했어요", body }); }
    else ins.push({ tone: "info", icon: "users", title: "한국인과 전체 평가가 비슷해요", body });
  }
  const kp = pr.filter((p) => p.rating_kr && !p.rating_all);
  for (const p of kp.slice(0, 2)) {
    hasKr = true;
    const v = Number(p.rating_kr), pct = p.pct_kr;
    const tone: Tone = pct != null ? (pct >= 75 ? "good" : pct <= 25 ? "warn" : "info") : v >= 9 ? "good" : v <= 8 ? "warn" : "info";
    pts += tone === "good" ? 1 : tone === "warn" ? -1 : 0;
    ins.push({ tone, icon: "flag", title: `${pname(p.platform)} 한국인 평점 ${f1(v)}점`,
      body: `한국 투숙객 ${(p.count_kr ?? 0).toLocaleString()}명이 남긴 평가${pct != null ? `예요. 같은 플랫폼의 다른 숙소 중 상위 ${Math.max(1, 100 - pct)}%` : ""}예요.` });
  }
  if (h.kr_index != null) {
    hasKr = true;
    const top = Math.max(1, 100 - h.kr_index);
    if (h.kr_index >= 75) { pts += 1; ins.push({ tone: "good", icon: "trophy", title: `한국인 평가 상위 ${top}%`, body: `${h.area}에서 분석한 숙소 중 한국인 평가가 높은 편이에요.` }); }
    else if (h.kr_index <= 25) { pts -= 1; ins.push({ tone: "warn", icon: "alert", title: "한국인 평가가 낮은 편이에요", body: `${h.area}에서 분석한 숙소 중 한국인 평가가 하위 ${100 - top}% 안에 들어요.` }); }
  }
  const rated = pr.filter((p) => p.rating_all).map((p) => ({ p: p.platform, v: Number(p.rating_all) }));
  if (rated.length >= 3) {
    const lo = rated.reduce((a, b) => (b.v < a.v ? b : a)), hi = rated.reduce((a, b) => (b.v > a.v ? b : a)), sp = hi.v - lo.v;
    const body = `${pname(lo.p)} ${f1(lo.v)}점부터 ${pname(hi.p)} ${f1(hi.v)}점까지, 차이는 ${f1(sp)}점이에요.`;
    if (sp <= 0.6) ins.push({ tone: "good", icon: "check", title: "사이트마다 평가가 일관돼요", body });
    else if (sp >= 1.2) ins.push({ tone: "warn", icon: "alert", title: "사이트마다 평가가 갈려요", body: body + " (점수 기준 차이도 포함돼요)" });
  }
  const vol = Math.max(0, ...pr.map((p) => p.count_all ?? 0));
  if (vol >= 1000) ins.push({ tone: "good", icon: "chart", title: `후기가 ${vol.toLocaleString()}건이나 쌓였어요`, body: "후기가 많아서 평점이 쉽게 흔들리지 않아요." });
  else if (vol > 0 && vol < 100) { pts -= 1; ins.push({ tone: "warn", icon: "chart", title: "후기가 아직 적어요", body: `가장 많은 플랫폼에도 ${vol}건뿐이라 평점이 달라질 수 있어요.` }); }
  for (const p of pr) if ((p.sample_n ?? 0) >= 50 && (p.count_kr ?? 0) < 20)
    ins.push({ tone: "info", icon: "users", title: `${pname(p.platform)}에는 한국인 후기가 거의 없어요`, body: `표본 ${p.sample_n}건 중 ${p.count_kr ?? 0}건뿐이라 이 플랫폼의 한국인 평점은 계산하지 않았어요.` });
  if (h.nations?.length) {
    const tot = h.nations.reduce((s, n) => s + n.count, 0);
    if (tot > 0) {
      const top = [...h.nations].sort((a, b) => b.count - a.count)[0];
      const share = Math.round((h.nations.filter((n) => isKr(n.country)).reduce((s, n) => s + n.count, 0) / tot) * 100);
      ins.push(share >= 15 ? { tone: "good", icon: "globe", title: `투숙객의 ${share}%가 한국인이에요`, body: "한국 여행자가 많이 찾는 숙소예요." }
        : { tone: "info", icon: "globe", title: `가장 많이 묵는 나라는 ${koCountry(top.country)}예요`, body: `표본의 ${Math.round((top.count / tot) * 100)}%를 차지하고, 한국인은 ${share}%예요.` });
    }
  }
  const am = h.facts?.amenities;
  if (am && "korean_staff" in am) ins.push(am.korean_staff ? { tone: "good", icon: "language", title: "한국어 응대가 가능해요", body: "숙소 정보에 한국어가 지원 언어로 표시돼 있어요." }
    : { tone: "info", icon: "language", title: "한국어 응대 정보는 없어요", body: "지원 언어에 한국어가 없어요. 번역 앱을 준비하면 좋아요." });

  const verdict: { tone: Tone; label: string } = !hasKr ? { tone: "info", label: "분석 중" } : pts >= 2 ? { tone: "good", label: "한국인 추천" } : pts <= -1 ? { tone: "warn", label: "확인 필요" } : { tone: "info", label: "무난해요" };

  const n = rated.length + kp.length;
  let t = n >= 6 ? 40 : n >= 3 ? 28 : 12;
  const reasons = [`${n}개 플랫폼에서 평점을 모았어요`];
  t += vol >= 1000 ? 25 : vol >= 300 ? 15 : 6; reasons.push(`가장 큰 플랫폼의 후기 ${vol.toLocaleString()}건`);
  if (pair) { t += 25; reasons.push(`같은 플랫폼에서 한국인 후기 ${pair.count_kr}건을 비교했어요`); }
  else if (kp.some((p) => (p.count_kr ?? 0) >= 50)) { t += 15; reasons.push("한국 예약 플랫폼의 후기를 반영했어요"); }
  else reasons.push("한국인 후기가 충분하지 않아요");
  if (h.nations?.length) { t += 10; reasons.push("투숙객 국적 분포를 확인했어요"); }
  t = Math.min(100, t);
  return { verdict, insights: ins, trust: { score: t, level: t >= 70 ? "높음" : t >= 45 ? "보통" : "낮음", reasons } };
}
