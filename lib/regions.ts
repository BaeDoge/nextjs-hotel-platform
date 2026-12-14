import type { Hotel } from "./data";

export const COUNTRY_KO: Record<string, string> = { jp: "일본", kr: "대한민국", tw: "대만", th: "태국", vn: "베트남", hk: "홍콩", sg: "싱가포르", us: "미국", cn: "중국", fr: "프랑스", it: "이탈리아", es: "스페인", gb: "영국", my: "말레이시아", ph: "필리핀", id: "인도네시아" };
export const SLUG_KO: Record<string, string> = { 오사카: "osaka", 도쿄: "tokyo", 교토: "kyoto", 후쿠오카: "fukuoka", 삿포로: "sapporo", 오키나와: "okinawa", 강릉: "gangneung", 제주도: "jeju", 제주: "jeju", 부산: "busan", 서울: "seoul", 속초: "sokcho", 여수: "yeosu" };
export const slugify = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || encodeURIComponent(s);
export const flag = (cc: string) => cc.toUpperCase().replace(/./g, (c) => String.fromCodePoint(127397 + c.charCodeAt(0)));
export const COMING_SOON: { cc: string; regions: string[] }[] = [{ cc: "kr", regions: ["강릉", "제주도"] }];

type Destination = { slug: string; name: string };
type Subregion = { slug: string; name: string; hotels: Hotel[] };
export type DestinationRegion = Destination & { hotels: Hotel[]; subregions: Subregion[] };
export type RegionGroup = { cc: string; country: string; regions: DestinationRegion[] };

// 한국은 상위 여행 권역으로 묶고, 원래 세부 지역 slug는 별칭으로 유지한다.
const KOREA_PARENT: Record<string, Destination> = {
  "bongpyeong-myeon": { slug: "gangwon-do", name: "강원도" },
  "toseong-myeon": { slug: "gangwon-do", name: "강원도" },
  gangneung: { slug: "gangwon-do", name: "강원도" },
  sokcho: { slug: "gangwon-do", name: "강원도" },
  pyeongchang: { slug: "gangwon-do", name: "강원도" },
  "pyeongchang-gun": { slug: "gangwon-do", name: "강원도" },
  goseong: { slug: "gangwon-do", name: "강원도" },
  yangyang: { slug: "gangwon-do", name: "강원도" },
  jeongseon: { slug: "gangwon-do", name: "강원도" },
  hongcheon: { slug: "gangwon-do", name: "강원도" },
  chuncheon: { slug: "gangwon-do", name: "강원도" },
  wonju: { slug: "gangwon-do", name: "강원도" },
  donghae: { slug: "gangwon-do", name: "강원도" },
  samcheok: { slug: "gangwon-do", name: "강원도" },
  taebaek: { slug: "gangwon-do", name: "강원도" },
  inje: { slug: "gangwon-do", name: "강원도" },
  yeongwol: { slug: "gangwon-do", name: "강원도" },
  hoengseong: { slug: "gangwon-do", name: "강원도" },
  cheorwon: { slug: "gangwon-do", name: "강원도" },
  hwacheon: { slug: "gangwon-do", name: "강원도" },
  yanggu: { slug: "gangwon-do", name: "강원도" },
  jeju: { slug: "jeju-do", name: "제주도" },
  busan: { slug: "busan", name: "부산" },
  seoul: { slug: "seoul", name: "서울" },
};

export function destinationOf(hotel: Hotel): Destination {
  const localSlug = hotel.region_slug || slugify(hotel.region || hotel.area);
  if (hotel.country_code === "kr") {
    return KOREA_PARENT[localSlug] ?? { slug: localSlug, name: hotel.region || hotel.area || localSlug };
  }
  return { slug: localSlug, name: hotel.region || hotel.area || localSlug };
}

export function groupHotels(hotels: Hotel[]): RegionGroup[] {
  const countries = new Map<string, RegionGroup>();
  for (const hotel of hotels) {
    const cc = hotel.country_code;
    const group = countries.get(cc) ?? { cc, country: hotel.country || COUNTRY_KO[cc] || cc.toUpperCase(), regions: [] };
    const destination = destinationOf(hotel);
    let region = group.regions.find((item) => item.slug === destination.slug);
    if (!region) {
      region = { ...destination, hotels: [], subregions: [] };
      group.regions.push(region);
    }
    region.hotels.push(hotel);
    let subregion = region.subregions.find((item) => item.slug === hotel.region_slug);
    if (!subregion) {
      subregion = { slug: hotel.region_slug, name: hotel.region || hotel.area, hotels: [] };
      region.subregions.push(subregion);
    }
    subregion.hotels.push(hotel);
    countries.set(cc, group);
  }
  return [...countries.values()]
    .map((group) => ({
      ...group,
      regions: group.regions.map((region) => ({
        ...region,
        subregions: [...region.subregions].sort((a, b) => b.hotels.length - a.hotels.length),
      })).sort((a, b) => b.hotels.length - a.hotels.length),
    }))
    .sort((a, b) => b.regions.reduce((sum, region) => sum + region.hotels.length, 0) - a.regions.reduce((sum, region) => sum + region.hotels.length, 0));
}
