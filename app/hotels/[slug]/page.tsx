import Link from "next/link";
import { notFound } from "next/navigation";
import { getHotels, gapOf } from "@/lib/data";
import { Cover, Badge, Gap, GapMeter, NationBars, PlatformBoard, PriceLine } from "../../components";
export const revalidate = 3600;
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const h = (await getHotels()).find((x) => x.slug === slug);
  return h ? { title: `${h.name_ko} 한국인 평점·가격 흐름`, description: h.summary_ko } : {};
}
export default async function HotelPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const all = await getHotels();
  const h = all.find((x) => x.slug === slug);
  if (!h) notFound();
  const g = gapOf(h);
  const share = h.count_all ? Math.round((h.count_kr / h.count_all) * 100) : 0;
  return (
    <main className="wrap detail">
      <Link href="/" className="back">목록으로</Link>
      <Cover h={h} />
      {h.images && h.images.length > 1 && <div className="gallery">{h.images.slice(1, 5).map((u) => <img key={u} src={u} alt={h.name_ko} />)}</div>}
      <h1>{h.name_ko}</h1>
      <p className="sub">{h.name_en}, {h.area}{h.stars ? `, ${h.stars}성급` : ""}</p>
      <Badge h={h} />
      {h.kr_index != null && <p className="rankline">{h.area} 숙소 {all.length}곳 중 한국인 평가 상위 {Math.max(1, 100 - h.kr_index)}%</p>}
      <p className="sum">{h.summary_ko}</p>
      {h.platforms && h.platforms.length > 0 && <section><h2>플랫폼별 평점</h2>
        <p className="pnote">점수 기준이 사이트마다 달라서, 한국인 비교는 같은 플랫폼의 같은 표본 안에서만 하고 "상위 N%"는 같은 플랫폼의 다른 숙소와 비교한 값이에요.</p>
        <PlatformBoard items={h.platforms} /></section>}
      {g !== null && <section><h2>두 개의 시선</h2>
        <div className="duo"><Gap v={g} />
          <p>{h.basis === "same" ? `한국인 ${h.rating_kr.toFixed(1)}점, 전체 ${h.rating_all.toFixed(1)}점(같은 표본). 한국인 후기는 표본의 ${share}%예요.`
            : `한국 플랫폼 평균 ${h.rating_kr.toFixed(1)}점, 전 세계 플랫폼 평균 ${h.rating_all.toFixed(1)}점이에요. 플랫폼마다 점수 체계가 달라 참고용이에요.`}</p></div>
        <GapMeter all={h.rating_all} kr={h.rating_kr} /></section>}
      {h.nations.length > 0 && <section><h2>어느 나라 투숙객이 얼마나, 몇 점 줬나</h2><NationBars nations={h.nations} /></section>}
      {h.prices.length > 1 && <section><h2>가격 흐름</h2><PriceLine prices={h.prices} /></section>}
      <a className="cta" href={h.affiliate_url} target="_blank" rel="sponsored noopener noreferrer">Expedia에서 오늘 가격 보기</a>
    </main>
  );
}
