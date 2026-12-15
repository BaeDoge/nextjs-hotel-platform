import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getHotels } from "@/lib/data";
import { flag, groupHotels } from "@/lib/regions";
import { Icon } from "../ui/Icon";
import { Reveal } from "../ui/motion";

export const revalidate = 3600;
export async function generateStaticParams() { return groupHotels(await getHotels()).map((g) => ({ country: g.cc })); }
export async function generateMetadata({ params }: { params: Promise<{ country: string }> }): Promise<Metadata> {
  const { country } = await params;
  const g = groupHotels(await getHotels()).find((x) => x.cc === country);
  return g ? { title: `${g.country} 호텔 한국인 후기 분석`, description: `${g.country}의 지역별 숙소를 한국인 후기 기준으로 분석했어요.`, alternates: { canonical: `/${g.cc}` } } : {};
}

export default async function CountryPage({ params }: { params: Promise<{ country: string }> }) {
  const { country } = await params;
  const g = groupHotels(await getHotels()).find((x) => x.cc === country);
  if (!g) notFound();
  return (
    <main className="wrap detail">
      <Link href="/#destinations" className="back"><Icon name="back" size={16} /> 여행지 다시 고르기</Link>
      <Reveal><div className="sec-h"><h1 className="h1">{flag(g.cc)} {g.country}</h1><p>지역을 고르면 숙소 분석을 볼 수 있어요.</p></div></Reveal>
      <div className="grid">
        {g.regions.map((r, i) => (
          <Link key={r.slug} href={`/${g.cc}/${r.slug}`} className="card region" style={{ animationDelay: `${i * 70}ms` }}>
            <div className="card-img">{r.hotels[0]?.hero_image ? <img src={r.hotels[0].hero_image} alt={`${r.name} 대표 사진`} referrerPolicy="no-referrer" loading="lazy" /> : <div className="ph" />}<div className="card-shade" /></div>
            <div className="card-b"><h3>{r.name}</h3><p className="en">세부 지역 {r.subregions.length}곳 · 숙소 {r.hotels.length}곳 분석</p></div>
          </Link>
        ))}
      </div>
    </main>
  );
}
