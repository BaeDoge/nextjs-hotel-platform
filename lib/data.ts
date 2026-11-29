import { createClient } from "@supabase/supabase-js";
import fs from "node:fs";
import path from "node:path";
export type PlatformRating = { platform: string; rating_all: number | null; count_all: number | null; rating_kr: number | null; count_kr: number | null;
  sample_all?: number | null; sample_n?: number | null; kr_basis?: string | null; pct_all?: number | null; pct_kr?: number | null };
export type Hotel = {
  slug: string; name_ko: string; name_en: string; area: string; stars: number;
  hero_image: string | null; images?: string[]; platforms?: PlatformRating[]; basis?: "same" | "cross"; kr_index?: number | null; kr_tier?: "good" | "bad" | "mid" | null; affiliate_url: string;
  korean_service: "yes" | "partial" | "unknown"; summary_ko: string;
  rating_all: number; count_all: number; rating_kr: number; count_kr: number;
  nations: { country: string; count: number; avg: number }[];
  prices: { d: string; krw: number }[];
};
const mk = (base: number, amp: number) =>
  Array.from({ length: 30 }, (_, i) => ({ d: `D-${29 - i}`, krw: Math.round(base + Math.sin(i / 3) * amp + (i % 7 === 5 ? amp : 0)) }));
// 샘플 데이터(가상). Supabase 연결 전 화면 확인용
export const SAMPLE: Hotel[] = [
  { slug: "sample-namba-river", name_ko: "난바 리버 호텔 (샘플)", name_en: "Namba River Hotel", area: "난바", stars: 4, hero_image: null,
    affiliate_url: "https://www.expedia.com/", korean_service: "yes", summary_ko: "역에서 도보 3분, 방음 후기가 좋아요. 욕실이 좁다는 의견이 있어요.",
    rating_all: 8.3, count_all: 2140, rating_kr: 8.9, count_kr: 512, basis: "same",
    platforms: [{ platform: "expedia", rating_all: 8.6, count_all: 1200, rating_kr: null, count_kr: 0 }, { platform: "booking", rating_all: 8.3, count_all: 300, rating_kr: 8.9, count_kr: 62 },
      { platform: "trip", rating_all: 8.1, count_all: 540, rating_kr: null, count_kr: 0 }, { platform: "yeogi", rating_all: null, count_all: 0, rating_kr: 9.0, count_kr: 812 }],
    nations: [{ country: "대한민국", count: 512, avg: 8.9 }, { country: "중국", count: 640, avg: 8.1 }, { country: "미국", count: 310, avg: 8.4 }, { country: "대만", count: 280, avg: 8.2 }, { country: "호주", count: 150, avg: 8.5 }],
    prices: mk(142000, 14000) },
  { slug: "sample-umeda-hill", name_ko: "우메다 힐 호텔 (샘플)", name_en: "Umeda Hill Hotel", area: "우메다", stars: 3, hero_image: null,
    affiliate_url: "https://www.expedia.com/", korean_service: "partial", summary_ko: "조식 평가가 높고 객실이 넓은 편이에요. 한국어 안내는 일부만 가능해요.",
    rating_all: 8.6, count_all: 980, rating_kr: 8.2, count_kr: 140,
    nations: [{ country: "미국", count: 300, avg: 8.8 }, { country: "대한민국", count: 140, avg: 8.2 }, { country: "중국", count: 260, avg: 8.5 }, { country: "영국", count: 120, avg: 8.9 }],
    prices: mk(118000, 9000) },
  { slug: "sample-shinsaibashi-inn", name_ko: "신사이바시 인 (샘플)", name_en: "Shinsaibashi Inn", area: "신사이바시", stars: 3, hero_image: null,
    affiliate_url: "https://www.expedia.com/", korean_service: "unknown", summary_ko: "쇼핑가 한복판이라 늦게까지 소음이 있다는 후기가 있어요.",
    rating_all: 8.0, count_all: 1500, rating_kr: 8.1, count_kr: 330,
    nations: [{ country: "중국", count: 520, avg: 7.9 }, { country: "대한민국", count: 330, avg: 8.1 }, { country: "대만", count: 300, avg: 8.0 }],
    prices: mk(96000, 8000) },
];
const wavg = (rows: any[], r: string, c: string) => {
  const n = rows.reduce((s, x) => s + (x[c] ?? 0), 0);
  return n ? rows.reduce((s, x) => s + (x[r] ?? 0) * (x[c] ?? 0), 0) / n : 0;
};
const sum = (rows: any[], c: string) => rows.reduce((s, x) => s + (x[c] ?? 0), 0);
// 같은 플랫폼의 같은 표본에서 전체/한국인을 비교할 수 있으면 "same", 아니면 플랫폼 평균끼리 비교하는 "cross"
function headline(pr: any[]) {
  const b = pr.filter((x) => x.rating_kr && (x.sample_all || x.rating_all) && x.count_kr >= 20).sort((p, q) => q.count_kr - p.count_kr)[0];
  if (b) return { rating_all: Number(b.sample_all ?? b.rating_all), count_all: (b.sample_n ?? b.count_all) as number, rating_kr: Number(b.rating_kr), count_kr: b.count_kr as number, basis: "same" as const };
  const g = pr.filter((x) => x.rating_all), k = pr.filter((x) => x.rating_kr);
  return { rating_all: wavg(g, "rating_all", "count_all"), count_all: sum(g, "count_all"), rating_kr: wavg(k, "rating_kr", "count_kr"), count_kr: sum(k, "count_kr"), basis: "cross" as const };
}

// 사이트마다 점수 척도가 다르므로, 같은 플랫폼에 올라온 다른 숙소들과 비교한 "상대 순위"를 계산한다.
// 숙소가 MIN_PEERS곳 이상 모여야 의미가 있어 그 전에는 null.
const MIN_PEERS = 8;
const pctRank = (vals: number[], v: number) => Math.round(((vals.filter((x) => x < v).length + vals.filter((x) => x === v).length / 2) / vals.length) * 100);
function withStanding(hotels: Hotel[]): Hotel[] {
  const pool: Record<string, number[]> = {};
  for (const h of hotels) for (const p of h.platforms ?? []) {
    if (p.rating_all) (pool[`${p.platform}:all`] ??= []).push(Number(p.rating_all));
    if (p.rating_kr) (pool[`${p.platform}:kr`] ??= []).push(Number(p.rating_kr));
  }
  const hs = hotels.map((h) => {
    const platforms = (h.platforms ?? []).map((p) => {
      const a = pool[`${p.platform}:all`], k = pool[`${p.platform}:kr`];
      return { ...p, pct_all: p.rating_all && a && a.length >= MIN_PEERS ? pctRank(a, Number(p.rating_all)) : null,
        pct_kr: p.rating_kr && k && k.length >= MIN_PEERS ? pctRank(k, Number(p.rating_kr)) : null };
    });
    const ks = platforms.map((p) => p.pct_kr).filter((x): x is number => x != null);
    return { ...h, platforms, kr_index: ks.length ? Math.round(ks.reduce((s, x) => s + x, 0) / ks.length) : null } as Hotel;
  });
  const idx = hs.map((h) => h.kr_index).filter((x): x is number => x != null).sort((a, b) => a - b);
  if (idx.length < MIN_PEERS) return hs.map((h) => ({ ...h, kr_tier: null }));
  const lo = idx[Math.floor(idx.length * 0.25)], hi = idx[Math.ceil(idx.length * 0.75) - 1];
  return hs.map((h) => ({ ...h, kr_tier: h.kr_index == null ? null : h.kr_index >= hi ? "good" : h.kr_index <= lo ? "bad" : "mid" }) as Hotel);
}

// Supabase 없이도 수집 결과를 바로 볼 수 있게 pipeline/out/*.json(dry-run 결과)을 읽는다 (로컬 미리보기용)
function localHotels(): Hotel[] {
  const dir = path.join(process.cwd(), "pipeline", "out");
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir).filter((f) => f.endsWith(".json") && f !== "batch_state.json").flatMap((f) => {
    try {
      const j = JSON.parse(fs.readFileSync(path.join(dir, f), "utf-8"));
      if (!j.info?.name || !Array.isArray(j.results)) return [];
      const pr: PlatformRating[] = j.results.map((r: any) => ({ platform: r.platform, rating_all: r.rating_all, count_all: r.count_all, rating_kr: r.rating_kr, count_kr: r.count_kr, sample_all: r.sample_all, sample_n: r.sample_n, kr_basis: r.kr_basis }));
      const nat = j.results.find((r: any) => r.sample_all && r.rating_kr && r.count_kr >= 20 && r.nations?.length) ?? j.results.find((r: any) => r.nations?.length);
      return [{
        slug: j.info.slug, name_ko: j.name_ko || j.info.name, name_en: j.info.name, area: j.area || "오사카", stars: 0,
        hero_image: j.info.images?.[0] ?? null, images: j.info.images ?? [],
        affiliate_url: j.affiliate_url || j.results.find((r: any) => r.platform === "expedia")?.url || "https://www.expedia.com/",
        korean_service: "unknown", summary_ko: j.summary_ko || "", ...headline(pr), platforms: pr,
        nations: (nat?.nations ?? []).map((n: any) => ({ country: n.country, count: n.count, avg: Number(n.avg_rating) })), prices: [],
      } as Hotel];
    } catch { return []; }
  });
}
async function loadHotels(): Promise<Hotel[]> {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL, key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) { const l = localHotels(); return l.length ? l : SAMPLE; }
  const { data, error } = await createClient(url, key)
    .from("hotels").select("*, platform_ratings(*), nationality_stats(*), price_snapshots(*)").eq("published", true);
  if (error || !data?.length) { const l = localHotels(); return l.length ? l : SAMPLE; }
  return data.map((h: any) => ({
    ...h, ...headline(h.platform_ratings), platforms: h.platform_ratings,
    nations: h.nationality_stats.map((n: any) => ({ country: n.country, count: n.count, avg: Number(n.avg_rating) })),
    prices: h.price_snapshots.sort((a: any, b: any) => a.captured_at.localeCompare(b.captured_at)).map((p: any) => ({ d: p.captured_at, krw: p.price_krw })),
  }));
}
export async function getHotels(): Promise<Hotel[]> { return withStanding(await loadHotels()); }
export const gapOf = (h: Hotel): number | null => (h.rating_kr > 0 && h.rating_all > 0 ? +(h.rating_kr - h.rating_all).toFixed(1) : null);
