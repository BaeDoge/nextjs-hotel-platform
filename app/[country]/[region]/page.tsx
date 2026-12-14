import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { getHotels } from "@/lib/data";
import { satisfaction } from "@/lib/insights";
import { flag, groupHotels } from "@/lib/regions";
import { Explorer } from "../../ui/Explorer";
import { HotelMap } from "../../ui/HotelMap";
import { Icon } from "../../ui/Icon";
import { Reveal } from "../../ui/motion";

export const revalidate = 3600;
export async function generateStaticParams() { return groupHotels(await getHotels()).flatMap((g) => g.regions.flatMap((r) => [...new Set([r.slug, ...r.subregions.map((s) => s.slug)])].map((region) => ({ country: g.cc, region })))); }
export async function generateMetadata({ params }: { params: Promise<{ country: string; region: string }> }): Promise<Metadata> {
  const { country, region } = await params;
  const g = groupHotels(await getHotels()).find((x) => x.cc === country), r = g?.regions.find((x) => x.slug === region || x.subregions.some((s) => s.slug === region));
  return g && r ? { title: `${r.name} 호텔 한국인 후기 분석`, description: `${r.name} 숙소 ${r.hotels.length}곳을 한국인 후기 기준으로 분석했어요. 방음·수압·주차 같은 단점과 위치를 한눈에 확인하세요.`, alternates: { canonical: `/${g.cc}/${r.slug}` } } : {};
}

export default async function RegionPage({ params }: { params: Promise<{ country: string; region: string }> }) {
  const { country, region } = await params;
  const g = groupHotels(await getHotels()).find((x) => x.cc === country), r = g?.regions.find((x) => x.slug === region || x.subregions.some((s) => s.slug === region));
  if (!g || !r) notFound();
  if (region !== r.slug) redirect(`/${g.cc}/${r.slug}`);
  const pins = r.hotels.filter((h) => h.lat != null && h.lng != null).map((h) => ({ slug: h.slug, name: h.name_ko, lat: h.lat as number, lng: h.lng as number, sat: satisfaction(h)?.satisfied ?? null }));
  return (
    <main className="wrap detail">
      <Link href={`/${g.cc}`} className="back"><Icon name="back" size={16} /> {g.country}</Link>
      <Reveal><div className="sec-h"><h1 className="h1">{flag(g.cc)} {g.country} · {r.name} 숙소</h1><p>한국인 후기 기준으로 분석한 숙소 {r.hotels.length}곳이에요. {r.subregions.length > 1 ? `포함 지역: ${r.subregions.map((s) => s.name).join(" · ")}. ` : ""}지도의 색은 한국인 만족도(초록: 높음, 주황: 낮음)예요.</p></div></Reveal>
      {pins.length > 0 && <Reveal><section className="panel mapwrap"><HotelMap pins={pins} height={360} /></section></Reveal>}
      <section className="sec" id="explore"><Explorer hotels={r.hotels} /></section>
    </main>
  );
}
