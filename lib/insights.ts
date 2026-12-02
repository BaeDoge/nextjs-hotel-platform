import type { Hotel } from "./data";

export type Tone = "good" | "warn" | "info";
export type Aspect = NonNullable<Hotel["analysis"]>["aspects"][number];

export const PLATFORM_NAME: Record<string, string> = { expedia: "Expedia", booking: "Booking.com", trip: "Trip.com", agoda: "Agoda", tripadvisor: "Tripadvisor", klook: "Klook",
  rakuten: "Rakuten Travel", jalan: "Jalan", ikyu: "Ikyu", myrealtrip: "마이리얼트립", google: "Google", yeogi: "여기어때", yanolja: "야놀자", triple: "트리플", hotelpass: "호텔패스", interpark: "인터파크" };
export const pname = (p: string) => PLATFORM_NAME[p] ?? p;
export const satisfaction = (h: Hotel) => (h.analysis?.satisfaction && (h.analysis.n_used ?? 0) >= 10 ? h.analysis.satisfaction : null);

// 한국인이 예약 전에 자주 확인하는 항목 (Expedia 숙소 페이지에 표시된 정보 기준, '있어요'로 확인된 것만 보여준다)
export const CHECKLIST = [
  { key: "korean_staff", label: "한국어 응대", icon: "language" }, { key: "breakfast", label: "조식", icon: "coffee" },
  { key: "bathtub", label: "욕조", icon: "bath" }, { key: "washer", label: "세탁", icon: "washer" },
  { key: "nosmoking", label: "금연", icon: "ban" }, { key: "front24", label: "24시간 프런트", icon: "clock" },
  { key: "luggage", label: "짐 보관", icon: "luggage" }, { key: "wifi", label: "무료 Wi-Fi", icon: "wifi" },
  { key: "aircon", label: "에어컨", icon: "snow" }, { key: "elevator", label: "엘리베이터", icon: "elevator" }, { key: "fridge", label: "냉장고", icon: "fridge" },
] as const;

// 후기에서 많이 나온 항목을 "예약 전에 알아둘 점"으로 풀어 쓴 문장
export const GOOD_LINE: Record<string, string> = {
  location: "역이 가깝고 이동이 편하다는 후기가 많아요", clean: "깨끗하다는 후기가 많아요", room: "객실이 넓다는 후기가 있어요", bed: "침구가 편하다는 후기가 많아요",
  bath: "욕실·대욕장이 만족스럽다는 후기가 많아요", noise: "조용하다는 후기가 많아요", staff: "직원 응대가 좋다는 후기가 많아요", food: "조식·라운지가 만족스럽다는 후기가 많아요",
  facility: "시설이 깔끔하다는 후기가 많아요", value: "가격 대비 만족스럽다는 후기가 많아요", smell: "냄새 걱정이 적다는 후기가 있어요", around: "주변에 편의점·식당이 많아 편하다는 후기가 많아요",
};
export const BAD_LINE: Record<string, string> = {
  location: "위치·이동이 불편하다는 후기가 있어요", clean: "청결이 아쉽다는 후기가 있어요", room: "객실이 좁다는 후기가 많아요. 큰 캐리어나 3인 이상이면 객실 크기를 확인하세요", bed: "침대가 불편하다는 후기가 있어요",
  bath: "욕실이 불편하다는 후기가 있어요", noise: "소음 후기가 있어요. 조용한 객실(고층·안쪽)을 요청해 보세요", staff: "응대가 아쉽다는 후기가 있어요", food: "조식·라운지가 아쉽다는 후기가 있어요",
  facility: "시설이 낡았다는 후기가 있어요", value: "가격 대비 아쉽다는 후기가 있어요", smell: "냄새·흡연 관련 언급이 있어요", around: "주변이 불편하다는 후기가 있어요",
};

export function verdictOf(h: Hotel): { tone: Tone; label: string } | undefined {
  const s = satisfaction(h);
  if (!s || (h.analysis?.n_used ?? 0) < 30) return undefined;
  return s.satisfied >= 80 ? { tone: "good", label: "한국인 추천" } : s.satisfied < 60 ? { tone: "warn", label: "확인 필요" } : { tone: "info", label: "무난해요" };
}

export function topAspects(h: Hotel): { praise: Aspect[]; gripe: Aspect[] } {
  const a = h.analysis?.aspects ?? [];
  return {
    praise: [...a].filter((x) => x.pos >= 3 && x.pos > x.neg).sort((p, q) => q.pos - p.pos).slice(0, 3),
    gripe: [...a].filter((x) => x.neg >= 3 && x.neg / Math.max(1, x.mentions) >= 0.15).sort((p, q) => q.neg - p.neg).slice(0, 3),
  };
}
