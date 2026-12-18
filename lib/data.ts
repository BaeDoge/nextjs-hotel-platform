import { createClient } from "@supabase/supabase-js";
import { cache } from "react";
import fs from "node:fs";
import path from "node:path";
import { verdictOf } from "./insights";
import { COUNTRY_KO, SLUG_KO, slugify } from "./regions";

export type PlatformRating = { platform: string; rating_all: number | null; count_all: number | null; rating_kr: number | null; count_kr: number | null;
  sample_all?: number | null; sample_n?: number | null; kr_basis?: string | null; pct_all?: number | null; pct_kr?: number | null;
  peer_avg_all?: number | null; peer_n_all?: number; peer_avg_kr?: number | null; peer_n_kr?: number };
export type Nearby = { stations: { name: string; meters: number; walk_min: number; operator?: string | null }[]; counts: Record<string, number>; nearest?: Record<string, number> };
export type Facts = { place?: string | null; amenities?: Record<string, boolean>; stations?: { name: string; detail: string }[]; nearby?: Nearby | null; checkin?: string | null; checkout?: string | null; stars?: number | null };
export type ReviewExample = { src: string; text: string; lang?: string; translated?: boolean };
export type Topic = { key: string; label: string; mentions: number; pos: number; neg: number; mixed?: number; review_mentions?: number; review_pos?: number; review_neg?: number; review_mixed?: number;
  ko_mentions?: number; ko_pos?: number; ko_neg?: number; ko_mixed?: number; ko_review_mentions?: number; ko_review_pos?: number; ko_review_neg?: number; ko_review_mixed?: number; sites?: number };
export type Analysis = { n: number; n_used?: number; classification_version?: number; langs?: Record<string, number>; updated?: string;
  sources: { source: string; label: string; n: number; ko?: number; collected_texts?: number; total_reviews?: number | null }[];
  satisfaction: { satisfied: number; mixed?: number; neutral: number; dissatisfied: number } | null; overall?: { satisfied: number; mixed?: number; neutral: number; dissatisfied: number; n: number } | null;
  topics?: Topic[]; aspects?: Topic[]; travelers?: { key: string; label: string; n: number; satisfied: number | null }[];
  keywords: { pos: { word: string; count: number }[]; neg: { word: string; count: number }[] }; evidence?: Record<string, ReviewExample[]>; evidence_positive?: Record<string, ReviewExample[]>; evidence_mixed?: Record<string, ReviewExample[]> };
export type Hotel = {
  slug: string; name_ko: string; name_en: string; area: string; stars: number | null;
  hero_image: string | null; images?: string[]; affiliate_url: string;
  korean_service: "yes" | "partial" | "unknown"; summary_ko: string;
  rating_all: number; count_all: number; rating_kr: number; count_kr: number;
  nations: { country: string; count: number; avg: number }[];
  prices: { d: string; krw: number }[];
  platforms?: PlatformRating[]; basis?: "same" | "cross"; kr_index?: number | null; kr_tier?: "good" | "bad" | "mid" | null;
  facts?: Facts | null; updated_at?: string | null; verdict?: { tone: "good" | "warn" | "info"; label: string };
  analysis?: Analysis | null; lat?: number | null; lng?: number | null; nations_source?: string | null;
  country_code: string; country?: string | null; region: string; region_slug: string;
};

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

// 사이트마다 점수 척도가 다르므로, 같은 플랫폼에 올라온 다른 숙소들과 비교한 "상대 순위"와 지역 평균을 계산한다.
// 순위는 숙소가 MIN_PEERS곳, 평균은 MIN_AVG곳 이상 모여야 의미가 있어 그 전에는 null.
const MIN_PEERS = 8, MIN_AVG = 3;
const pctRank = (vals: number[], v: number) => Math.round(((vals.filter((x) => x < v).length + vals.filter((x) => x === v).length / 2) / vals.length) * 100);
const mean = (v: number[]) => v.reduce((s, x) => s + x, 0) / v.length;
function withStanding(hotels: Hotel[]): Hotel[] {
  const pool: Record<string, number[]> = {};
  const add = (k: string, v: number) => (pool[k] ??= []).push(v);
  for (const h of hotels) {
    for (const p of h.platforms ?? []) { if (p.rating_all) add(`${p.platform}:all`, Number(p.rating_all)); if (p.rating_kr) add(`${p.platform}:kr`, Number(p.rating_kr)); }
    if (h.analysis?.satisfaction && (h.analysis.n_used ?? 0) >= 30) add("analysis:kr", h.analysis.satisfaction.satisfied);
  }
  const hs = hotels.map((h) => {
    const platforms = (h.platforms ?? []).map((p) => {
      const a = pool[`${p.platform}:all`], k = pool[`${p.platform}:kr`];
      return { ...p,
        pct_all: p.rating_all && a && a.length >= MIN_PEERS ? pctRank(a, Number(p.rating_all)) : null,
        pct_kr: p.rating_kr && k && k.length >= MIN_PEERS ? pctRank(k, Number(p.rating_kr)) : null,
        peer_avg_all: p.rating_all && a && a.length >= MIN_AVG ? +mean(a).toFixed(2) : null, peer_n_all: a?.length ?? 0,
        peer_avg_kr: p.rating_kr && k && k.length >= MIN_AVG ? +mean(k).toFixed(2) : null, peer_n_kr: k?.length ?? 0 };
    });
    const ks = platforms.map((p) => p.pct_kr).filter((x): x is number => x != null);
    const an = pool["analysis:kr"];
    if (h.analysis?.satisfaction && (h.analysis.n_used ?? 0) >= 30 && an && an.length >= MIN_PEERS) ks.push(pctRank(an, h.analysis.satisfaction.satisfied));
    return { ...h, platforms, kr_index: ks.length ? Math.round(ks.reduce((s, x) => s + x, 0) / ks.length) : null } as Hotel;
  });
  const idx = hs.map((h) => h.kr_index).filter((x): x is number => x != null).sort((a, b) => a - b);
  if (idx.length < MIN_PEERS) return hs.map((h) => ({ ...h, kr_tier: null }));
  const lo = idx[Math.floor(idx.length * 0.25)], hi = idx[Math.ceil(idx.length * 0.75) - 1];
  return hs.map((h) => ({ ...h, kr_tier: h.kr_index == null ? null : h.kr_index >= hi ? "good" : h.kr_index <= lo ? "bad" : "mid" }) as Hotel);
}

// 나라/지역 정보가 없는 예전 데이터는 일본/오사카로 간주하고, 주소용 slug를 채운다.
const norm = (h: Hotel): Hotel => {
  const region = h.region || h.area || "오사카", cc = (h.country_code || "jp").toLowerCase();
  return { ...h, area: region, region, country_code: cc, country: h.country || COUNTRY_KO[cc] || null, region_slug: h.region_slug || SLUG_KO[region] || slugify(region) };
};

// data/hotels/*.json(사이트용) 또는 pipeline/out/*.json(수집 원본)을 읽는다. 두 형식 모두 지원.
function fromJson(j: any): Hotel | null {
  const info = j.info ?? {}, name = j.name_en ?? info.name, slug = j.slug ?? info.slug;
  if (!name || !slug) return null;
  const src: any[] = j.platforms ?? j.results ?? [];
  const pr: PlatformRating[] = src.map((r) => ({ platform: r.platform, rating_all: r.rating_all ?? null, count_all: r.count_all ?? null, rating_kr: r.rating_kr ?? null, count_kr: r.count_kr ?? null,
    sample_all: r.sample_all ?? null, sample_n: r.sample_n ?? null, kr_basis: r.kr_basis ?? null }));
  const nat = src.find((r) => r.sample_all && r.rating_kr && r.count_kr >= 20 && r.nations?.length) ?? src.find((r) => r.nations?.length);
  const images: string[] = (j.images ?? info.images_final ?? info.images ?? []).slice(0, 10);
  return norm({
    slug, name_ko: j.name_ko || name, name_en: name, area: j.region || j.area || "오사카", region: j.region || j.area, region_slug: j.region_slug, country_code: j.country_code, country: j.country, stars: j.stars ?? j.facts?.stars ?? null,
    hero_image: images[0] ?? null, images, affiliate_url: j.affiliate_url || src.find((r) => r.platform === "expedia")?.url || "https://www.expedia.com/",
    korean_service: j.facts?.amenities?.korean_staff ? "yes" : "unknown", summary_ko: j.summary_ko || "", ...headline(pr), platforms: pr,
    nations: (j.nations ?? nat?.nations ?? []).map((n: any) => ({ country: n.country, count: n.count, avg: Number(n.avg_rating ?? n.avg) })),
    prices: j.prices ?? [], facts: j.facts ?? info.facts ?? null, updated_at: j.updated_at ?? null,
    analysis: j.analysis ?? null, lat: j.lat ?? info.lat_lng?.[0] ?? null, lng: j.lng ?? info.lat_lng?.[1] ?? null, nations_source: j.nations_source ?? null,
  } as Hotel);
}
function readDir(dir: string): Hotel[] {
  const d = path.join(process.cwd(), ...dir.split("/"));
  if (!fs.existsSync(d)) return [];
  return fs.readdirSync(d).filter((f) => f.endsWith(".json") && f !== "batch_state.json").flatMap((f) => {
    try { const h = fromJson(JSON.parse(fs.readFileSync(path.join(d, f), "utf-8"))); return h ? [h] : []; } catch { return []; }
  });
}
function localHotels(): Hotel[] {
  const m = new Map<string, Hotel>();
  for (const h of [...readDir("pipeline/out"), ...readDir("data/hotels")]) m.set(h.slug, h);   // data/hotels가 우선
  const hs = [...m.values()];
  const bad = hs.filter((h) => !/\/affiliates\/|affcid=/.test(h.affiliate_url)).map((h) => h.slug);
  if (bad.length) console.warn(`[Stay-at] Expedia Creator 제휴 링크가 확인되지 않은 숙소 ${bad.length}곳: data/hotels/<slug>.json의 affiliate_url에 계정에서 발급받은 Creator 링크를 입력하세요 → ${bad.join(", ")}`);
  return hs;
}
async function loadHotels(): Promise<Hotel[]> {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL, key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (url && key) {
    const { data, error } = await createClient(url, key)
      .from("hotels").select("*, platform_ratings(*), nationality_stats(*), price_snapshots(*)").eq("published", true);
    if (error) {
      console.error("[Stay-at] Supabase 호텔 조회 실패:", error.message);
      throw new Error("운영 호텔 데이터를 Supabase에서 불러오지 못했습니다.");
    }
    return (data ?? []).map((h: any) => {
      const ratings = h.platform_ratings ?? [];
      const nations = h.nationality_stats ?? [];
      const prices = h.price_snapshots ?? [];
      return norm({
        ...h, ...headline(ratings), platforms: ratings,
        nations: nations.map((n: any) => ({ country: n.country, count: n.count, avg: Number(n.avg_rating) })),
        prices: [...prices].sort((a: any, b: any) => a.captured_at.localeCompare(b.captured_at))
          .map((p: any) => ({ d: p.captured_at, krw: p.price_krw })),
      });
    });
  }
  if (process.env.NODE_ENV !== "production") return localHotels();
  throw new Error("운영 환경에 Supabase 공개 접속 설정이 없습니다. 로컬 JSON으로 대체하지 않습니다.");
}
const hasData = (h: Hotel) => !!h.analysis || (h.platforms ?? []).some((p) => p.rating_all || p.rating_kr);
const hasTrackedAffiliateUrl = (h: Hotel): boolean => {
  try {
    const url = new URL(h.affiliate_url);
    const host = url.hostname.toLowerCase();
    const expediaHost = host === "expedia.com" || host.endsWith(".expedia.com");
    return expediaHost && (url.pathname.toLowerCase().includes("/affiliates/") || url.searchParams.has("affcid"));
  } catch {
    return false;
  }
};
export const getHotels = cache(async (): Promise<Hotel[]> =>
  withStanding((await loadHotels()).filter((h) => hasData(h) && hasTrackedAffiliateUrl(h)))
    .map((h) => ({ ...h, verdict: verdictOf(h) }))
);
