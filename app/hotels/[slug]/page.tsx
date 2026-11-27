import Link from "next/link";
import { notFound } from "next/navigation";
import { getHotels, gapOf } from "@/lib/data";
import { Cover, Badge, Gap, GapMeter, NationBars, PriceLine } from "../../components";
export const revalidate = 3600;
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const h = (await getHotels()).find((x) => x.slug === slug);
  return h ? { title: `${h.name_ko} 한국인 평점·가격 흐름`, description: h.summary_ko } : {};
}
export default async function HotelPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const h = (await getHotels()).find((x) => x.slug === slug);
  if (!h) notFound();
  const share = Math.round((h.count_kr / h.count_all) * 100);
  return (
    <main className="wrap detail">
      <Link href="/" className="back">오사카 목록으로</Link>
      <Cover h={h} />
      {h.images && h.images.length > 1 && <div className="gallery">{h.images.slice(1, 5).map((u) => <img key={u} src={u} alt={h.name_ko} />)}</div>}
      <h1>{h.name_ko}</h1>
      <p className="sub">{h.name_en}, {h.area}, {h.stars}성급</p>
      <Badge h={h} />
      <p className="sum">{h.summary_ko}</p>
      <section><h2>두 개의 시선</h2>
        <div className="duo"><Gap v={gapOf(h)} /><p>한국인 {h.rating_kr.toFixed(1)}점, 전체 {h.rating_all.toFixed(1)}점. 한국인 후기는 전체의 {share}%예요.</p></div>
        <GapMeter all={h.rating_all} kr={h.rating_kr} /></section>
      {h.platforms && h.platforms.length > 0 && <section><h2>플랫폼별 평점</h2><ul className="nations">{h.platforms.map((p: any) => (
        <li key={p.platform}><span className="nm">{p.platform}</span><span>{p.rating_all ? `전체 ${Number(p.rating_all).toFixed(1)}` : ""} {p.rating_kr ? `한국인 ${Number(p.rating_kr).toFixed(1)}` : ""}</span><span className="ct">{(p.count_all || p.count_kr || 0).toLocaleString()}건</span><span /></li>))}</ul></section>}
      <section><h2>어느 나라 투숙객이 얼마나, 몇 점 줬나</h2><NationBars nations={h.nations} /></section>
      <section><h2>가격 흐름</h2><PriceLine prices={h.prices} /></section>
      <a className="cta" href={h.affiliate_url} target="_blank" rel="sponsored noopener noreferrer">Expedia에서 오늘 가격 보기</a>
    </main>
  );
}
