import Link from "next/link";
import { notFound } from "next/navigation";
import { getHotels } from "@/lib/data";
import { CHECKLIST, buildInsights, gapOf } from "@/lib/insights";
import { Gallery } from "../../ui/Gallery";
import { Donut, GapMeter, PlatformBoard, PriceLine, TrustGauge } from "../../ui/Charts";
import { HotelCard } from "../../ui/HotelCard";
import { Icon } from "../../ui/Icon";
import { Reveal, Ring } from "../../ui/motion";

export const revalidate = 3600;
export async function generateStaticParams() { return (await getHotels()).map((h) => ({ slug: h.slug })); }
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const h = (await getHotels()).find((x) => x.slug === slug);
  return h ? { title: `${h.name_ko} 한국인 평점 분석`, description: h.summary_ko } : {};
}

export default async function HotelPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const all = await getHotels();
  const h = all.find((x) => x.slug === slug);
  if (!h) notFound();
  const { insights, trust, verdict } = buildInsights(h);
  const g = gapOf(h), am = h.facts?.amenities, stations = h.facts?.stations ?? [];
  const imgs = h.images?.length ? h.images : h.hero_image ? [h.hero_image] : [];
  const related = all.filter((x) => x.slug !== h.slug).slice(0, 3);
  const share = h.count_all ? Math.round((h.count_kr / h.count_all) * 100) : 0;
  return (
    <main className="wrap detail">
      <Link href="/#explore" className="back"><Icon name="back" size={16} /> 목록으로</Link>
      <Reveal><Gallery images={imgs} alt={h.name_ko} /></Reveal>

      <Reveal>
        <section className="d-head">
          <div>
            <div className="chips"><span className={`chip ${verdict.tone}`}>{verdict.label}</span><span className="chip plain">{h.area}</span>{h.stars ? <span className="chip plain">{h.stars}성급</span> : null}{h.kr_tier === "good" && <span className="chip kr">한국인 호평</span>}</div>
            <h1>{h.name_ko}</h1>
            <p className="sub">{h.name_en}</p>
            {h.kr_index != null && <p className="rankline"><Icon name="trophy" size={16} /> {h.area} 숙소 {all.length}곳 중 한국인 평가 상위 {Math.max(1, 100 - h.kr_index)}%</p>}
            <p className="sum">{h.summary_ko}</p>
          </div>
          <div className="rings">
            <Ring value={h.rating_kr} size={132} stroke={11} label="한국인" tone="kr" />
            <Ring value={h.rating_all} size={104} stroke={9} label="전체" tone="all" />
          </div>
        </section>
      </Reveal>

      <div className="bento">
        <Reveal className="b7"><section className="panel"><h2><Icon name="sparkle" size={18} /> 한국인 인사이트</h2>
          <ul className="ins">{insights.map((it, i) => <li key={i} className={it.tone}><span className="ins-i"><Icon name={it.icon} size={18} /></span><div><b>{it.title}</b><p>{it.body}</p></div></li>)}</ul>
          {insights.length === 0 && <p className="mute">분석할 데이터를 모으는 중이에요.</p>}
        </section></Reveal>

        <Reveal className="b5" delay={80}><section className="panel"><h2><Icon name="users" size={18} /> 한국인 vs 전체</h2>
          {g !== null ? <>
            <div className="duo"><span className={`gap ${g >= 0 ? "up" : "down"}`}>{g > 0 ? "+" : ""}{g.toFixed(1)}</span>
              <p>{h.basis === "same" ? `한국인 ${h.rating_kr.toFixed(1)}점, 전체 ${h.rating_all.toFixed(1)}점 (같은 표본). 한국인 후기는 표본의 ${share}%예요.` : `한국 플랫폼 평균 ${h.rating_kr.toFixed(1)}점, 전 세계 플랫폼 평균 ${h.rating_all.toFixed(1)}점이에요. 플랫폼마다 점수 기준이 달라 참고용이에요.`}</p></div>
            <GapMeter all={h.rating_all} kr={h.rating_kr} />
          </> : <p className="mute">한국인 평점을 수집하고 있어요.</p>}
          <div className="sep" />
          <h3>분석 신뢰도</h3><TrustGauge t={trust} />
        </section></Reveal>

        {h.platforms && h.platforms.length > 0 && <Reveal className="b12"><section className="panel"><h2><Icon name="layers" size={18} /> 플랫폼별 평점</h2>
          <p className="note">점수 기준이 사이트마다 달라서, 한국인 비교는 같은 플랫폼의 같은 표본 안에서만 하고 &quot;상위 N%&quot;는 같은 플랫폼의 다른 숙소와 비교한 값이에요.</p>
          <PlatformBoard items={h.platforms} /></section></Reveal>}

        {h.nations.length > 0 && <Reveal className="b5"><section className="panel"><h2><Icon name="globe" size={18} /> 어느 나라 투숙객이 묵었나</h2><Donut nations={h.nations} /></section></Reveal>}

        {am && Object.keys(am).length > 0 && <Reveal className={h.nations.length > 0 ? "b7" : "b12"}><section className="panel"><h2><Icon name="check" size={18} /> 예약 전 체크리스트</h2>
          <div className="checks">{CHECKLIST.map((c) => { const v = am[c.key]; return <div key={c.key} className={`chk ${v === true ? "yes" : v === false ? "no" : "unk"}`}><Icon name={c.icon} size={20} /><b>{c.label}</b><small>{v === true ? "있어요" : v === false ? "없어요" : "미확인"}</small></div>; })}</div>
          <p className="note">Expedia 숙소 페이지에 표시된 정보 기준이에요. &quot;미확인&quot;은 없다는 뜻이 아니라 페이지에서 확인하지 못했다는 뜻이에요.</p>
        </section></Reveal>}

        {(stations.length > 0 || h.facts?.checkin || h.facts?.checkout) && <Reveal className="b12"><section className="panel"><h2><Icon name="train" size={18} /> 위치와 이용 안내</h2>
          <div className="loc">
            {stations.map((s) => <div key={s.name} className="loc-i"><Icon name="train" size={18} /><b>{s.name}</b><span>{s.detail}</span></div>)}
            {h.facts?.checkin && <div className="loc-i"><Icon name="clock" size={18} /><b>체크인</b><span>{h.facts.checkin}</span></div>}
            {h.facts?.checkout && <div className="loc-i"><Icon name="clock" size={18} /><b>체크아웃</b><span>{h.facts.checkout}</span></div>}
          </div></section></Reveal>}

        {h.prices.length > 1 && <Reveal className="b12"><section className="panel"><h2><Icon name="chart" size={18} /> 가격 흐름</h2><PriceLine prices={h.prices} /></section></Reveal>}
      </div>

      {related.length > 0 && <section className="sec"><Reveal><div className="sec-h"><h2>다른 숙소도 볼까요</h2></div></Reveal><div className="grid">{related.map((r, i) => <HotelCard key={r.slug} h={r} i={i} />)}</div></section>}

      <div className="cta-bar"><div><b>{h.name_ko}</b><span>예약은 Expedia에서 이어져요</span></div>
        <a className="btn primary" href={h.affiliate_url} target="_blank" rel="sponsored noopener noreferrer">Expedia에서 오늘 가격 보기 <Icon name="arrow" size={18} /></a></div>
    </main>
  );
}
