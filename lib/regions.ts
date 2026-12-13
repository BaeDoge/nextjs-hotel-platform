import type { Hotel } from "./data";

export const COUNTRY_KO: Record<string, string> = { jp: "일본", kr: "대한민국", tw: "대만", th: "태국", vn: "베트남", hk: "홍콩", sg: "싱가포르", us: "미국", cn: "중국", fr: "프랑스", it: "이탈리아", es: "스페인", gb: "영국", my: "말레이시아", ph: "필리핀", id: "인도네시아" };
export const SLUG_KO: Record<string, string> = { 오사카: "osaka", 도쿄: "tokyo", 교토: "kyoto", 후쿠오카: "fukuoka", 삿포로: "sapporo", 오키나와: "okinawa", 강릉: "gangneung", 제주도: "jeju", 제주: "jeju", 부산: "busan", 서울: "seoul", 속초: "sokcho", 여수: "yeosu" };
export const slugify = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || encodeURIComponent(s);
export const flag = (cc: string) => cc.toUpperCase().replace(/./g, (c) => String.fromCodePoint(127397 + c.charCodeAt(0)));
// 아직 숙소가 없지만 곧 추가할 여행지 (여기만 고치면 랜딩에 "곧 만나요"로 표시됩니다)
export const COMING_SOON: { cc: string; regions: string[] }[] = [{ cc: "kr", regions: ["강릉", "제주도"] }];

export type RegionGroup = { cc: string; country: string; regions: { slug: string; name: string; hotels: Hotel[] }[] };
export function groupHotels(hotels: Hotel[]): RegionGroup[] {
  const m = new Map<string, RegionGroup>();
  for (const h of hotels) {
    const g = m.get(h.country_code) ?? { cc: h.country_code, country: h.country || COUNTRY_KO[h.country_code] || h.country_code.toUpperCase(), regions: [] };
    let r = g.regions.find((x) => x.slug === h.region_slug);
    if (!r) { r = { slug: h.region_slug, name: h.region, hotels: [] }; g.regions.push(r); }
    r.hotels.push(h); m.set(h.country_code, g);
  }
  return [...m.values()].map((g) => ({ ...g, regions: g.regions.sort((a, b) => b.hotels.length - a.hotels.length) })).sort((a, b) => b.regions.reduce((s, r) => s + r.hotels.length, 0) - a.regions.reduce((s, r) => s + r.hotels.length, 0));
}
