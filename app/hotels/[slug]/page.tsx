import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getHotels, type Hotel } from "@/lib/data";
import { CHECKLIST, issuesOf, pname, prebookFaq, satisfaction, topicInsights } from "@/lib/insights";
import { destinationOf } from "@/lib/regions";
import { SITE_URL, abs } from "@/lib/site";
import { Gallery } from "../../ui/Gallery";
import { KeywordCloud, SatisfactionBar } from "../../ui/Charts";
import { HotelCard } from "../../ui/HotelCard";
import { HotelMap } from "../../ui/HotelMap";
import { Icon } from "../../ui/Icon";
import { Reveal, Ring } from "../../ui/motion";
import { OverallReviewInsights, RatingCompare, TopicInsights } from "../../ui/Review";

export const revalidate = 3600;
function distanceKm(a: Hotel, b: Hotel): number | null {
  if (a.lat == null || a.lng == null || b.lat == null || b.lng == null) return null;
  const rad = (value: number) => value * Math.PI / 180;
  const dLat = rad(b.lat - a.lat), dLng = rad(b.lng - a.lng);
  const h = Math.sin(dLat / 2) ** 2
    + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h));
}

function formatTravelDetail(value: string): string {
  return value.replace(/(\d+)\s*min(?:ute)?s?/i, "$1분");
}

export async function generateStaticParams() { return (await getHotels()).map((h) => ({ slug: h.slug })); }

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const h = (await getHotels()).find((x) => x.slug === slug);
  if (!h) return {};
  const sat = satisfaction(h), iss = issuesOf(h).map((i) => i.label).slice(0, 2);
  const description = sat ? `${h.name_ko} 한국인 후기 ${h.analysis?.n_used}건 분석: ${sat.satisfied}%가 만족했어요.${iss.length ? ` 아쉬운 점: ${iss.join(", ")}.` : ""} 방음·수압·주차·엘리베이터 후기와 위치를 확인하세요.` : `${h.name_ko} 한국인 후기와 위치를 정리했어요.`;
  const img = h.images?.[0] ?? h.hero_image;
  return {
    title: `${h.name_ko} 후기 · 한국인 평점 분석`, description, alternates: { canonical: `/hotels/${h.slug}` },
    openGraph: { type: "website", title: `${h.name_ko} 한국인 후기 분석`, description, url: `/hotels/${h.slug}`, images: img ? [{ url: abs(img) }] : undefined },
    twitter: { card: "summary_large_image" },
  };
}

export default async function HotelPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const all = await getHotels();
  const h = all.find((x) => x.slug === slug);
  if (!h) notFound();
  const sat = satisfaction(h), an = h.analysis, near = h.facts?.nearby, am = h.facts?.amenities;
  const topicNotes = topicInsights(h);
  const faq = prebookFaq(h);
  const yes = CHECKLIST.filter((item) => am?.[item.key] === true);
  const kp = (h.platforms ?? []).find((p) => p.rating_kr && !p.rating_all && (p.count_kr ?? 0) >= 30);
  const imgs = h.images?.length ? h.images : h.hero_image ? [h.hero_image] : [];
  const parentRegion = destinationOf(h).slug;
  const sameRegion = all
    .filter((x) => x.slug !== h.slug && x.country_code === h.country_code && destinationOf(x).slug === parentRegion)
    .map((hotel) => ({ hotel, distance: distanceKm(h, hotel) }))
    .sort((a, b) => (a.distance ?? Number.POSITIVE_INFINITY) - (b.distance ?? Number.POSITIVE_INFINITY));
  // 지도에는 실제 근거리 숙소만 표시한다. 넓은 상위 권역의 숙소를 근처 위치처럼 섞지 않는다.
  const mapHotels = [h, ...sameRegion.filter((item) => item.distance != null && item.distance <= 30).map((item) => item.hotel)];
  const pins = mapHotels
    .filter((hotel) => hotel.lat != null && hotel.lng != null)
    .map((hotel) => ({ slug: hotel.slug, name: hotel.name_ko, lat: hotel.lat as number, lng: hotel.lng as number, sat: satisfaction(hotel)?.satisfied ?? null }));
  const related = sameRegion.slice(0, 4);
  const nUsed = an?.n_used ?? 0;
  const practicalFacts: { label: string; value: string }[] = [];
  if (h.facts?.checkin) practicalFacts.push({ label: "체크인", value: h.facts.checkin });
  if (h.facts?.checkout) practicalFacts.push({ label: "체크아웃", value: h.facts.checkout });
  for (const point of h.facts?.stations ?? []) {
    const airport = /airport/i.test(point.name);
    const pointName = /wonju|wju/i.test(point.name) ? "원주공항" : point.name.replace(/^Airport,\s*/i, "").replace(/\s*Airport$/i, " 공항");
    practicalFacts.push({ label: airport ? "주요 공항" : "주요 이동 지점", value: `${pointName} · ${formatTravelDetail(point.detail)}` });
  }
  if (near) {
    const countFacts = [
      { key: "convenience", label: "편의점", radius: "400m" },
      { key: "drugstore", label: "약국", radius: "600m" },
      { key: "supermarket", label: "마트", radius: "600m" },
      { key: "restaurant", label: "식당", radius: "400m" },
    ];
    for (const item of countFacts) {
      const count = near.counts?.[item.key];
      if (typeof count === "number") practicalFacts.push({ label: `${item.radius} 내 ${item.label}`, value: `${count}곳` });
    }
    if (near.stations?.[0]) {
      practicalFacts.push({ label: "가까운 철도역", value: `${near.stations[0].name} · 도보 약 ${near.stations[0].walk_min}분` });
    }
  }
  const ld = {
    "@context": "https://schema.org", "@type": "Hotel", name: h.name_ko, alternateName: h.name_en, url: `${SITE_URL}/hotels/${h.slug}`,
    image: imgs.slice(0, 5).map(abs), address: { "@type": "PostalAddress", addressLocality: h.region, addressCountry: h.country_code.toUpperCase() },
    ...(h.lat != null && h.lng != null ? { geo: { "@type": "GeoCoordinates", latitude: h.lat, longitude: h.lng } } : {}),
  };
  const crumbs = { "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: [
    { "@type": "ListItem", position: 1, name: "Stay-at", item: SITE_URL }, { "@type": "ListItem", position: 2, name: h.country || h.country_code, item: `${SITE_URL}/${h.country_code}` },
    { "@type": "ListItem", position: 3, name: destinationOf(h).name, item: `${SITE_URL}/${h.country_code}/${destinationOf(h).slug}` }, { "@type": "ListItem", position: 4, name: h.name_ko, item: `${SITE_URL}/hotels/${h.slug}` }] };
  return (
    <main className="wrap detail">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify([ld, crumbs]) }} />
      <Link href={`/${h.country_code}/${destinationOf(h).slug}`} className="back"><Icon name="back" size={16} /> {destinationOf(h).name} 숙소 목록</Link>
      <Reveal><Gallery images={imgs} alt={h.name_ko} /></Reveal>

      <Reveal>
        <section className="d-head">
          <div>
            <div className="chips">{h.verdict && <span className={`chip ${h.verdict.tone}`}>{h.verdict.label}</span>}<span className="chip plain">{h.region}</span>{h.stars ? <span className="chip plain">{h.stars}성급</span> : null}</div>
            <h1>{h.name_ko} <span className="h1s">한국인 후기 분석</span></h1>
            <p className="sub">{h.name_en}</p>
            <p className="sum">{sat ? `한국인 후기 ${nUsed.toLocaleString()}건 중 ${sat.satisfied}%가 만족했어요.` : kp ? `${pname(kp.platform)} 한국인 평점 ${Number(kp.rating_kr).toFixed(1)}점 (${(kp.count_kr ?? 0).toLocaleString()}명)` : "한국인 후기를 분석하고 있어요."}</p>
          </div>
          {sat && <div className="rings"><Ring value={sat.satisfied} max={100} decimals={0} suffix="%" size={132} stroke={11} label="한국인 만족" /></div>}
        </section>
      </Reveal>

      {an && sat ? (
        <Reveal><section className="panel key"><h2><Icon name="users" size={18} /> 한국인 후기 한눈에</h2>
          <p className="big-sat"><b>{nUsed.toLocaleString()}건</b> 중 <b className="gt">{sat.satisfied}%</b>가 만족했어요</p>
          <SatisfactionBar s={sat} />
          <div className="topic-summary">
            <h3>후기에서 많이 언급된 항목</h3>
            <TopicInsights items={topicNotes} />
          </div>
          <KeywordCloud kw={{ pos: an.keywords.pos, neg: an.keywords.neg }} />
        </section></Reveal>
      ) : (
        <Reveal><section className="panel"><h2><Icon name="users" size={18} /> 한국인 후기 한눈에</h2><p className="mute">한국인이 남긴 후기를 모아 분석하는 중이에요. 분석이 끝나면 만족도와 칭찬·단점이 여기에 표시돼요.</p></section></Reveal>
      )}

      {an && <Reveal><OverallReviewInsights analysis={an} /></Reveal>}

      <div className="bento">
        {pins.length > 0 && <Reveal className={practicalFacts.length || yes.length ? "b7" : "b12"}><section className="panel"><h2><Icon name="train" size={18} /> 위치 <small className="mute">{h.facts?.place ?? h.region}</small></h2>
          <HotelMap pins={pins} current={h.slug} height={340} />
          {h.lat != null && h.lng != null && <div className="mapfoot"><a className="btn ghost" href={`https://www.google.com/maps/search/?api=1&query=${h.lat},${h.lng}`} target="_blank" rel="noopener noreferrer">Google 지도에서 열기</a></div>}</section></Reveal>}
        {(practicalFacts.length > 0 || yes.length > 0) && <Reveal className="b5" delay={80}><section className="panel"><h2><Icon name="check" size={18} /> 숙박 전 알아두면 좋아요</h2>
          {practicalFacts.length > 0 && <div className="practical-grid">{practicalFacts.map((item) => <div className="practical-item" key={item.label}><small>{item.label}</small><b>{item.value}</b></div>)}</div>}
          {yes.length > 0 && <div className="practical-amenities">{yes.map((item) => <span className="nchip on" key={item.key}><Icon name={item.icon} size={14} /> {item.label}</span>)}</div>}
        </section></Reveal>}
      </div>

      {h.platforms && h.platforms.some((p) => p.rating_all || p.rating_kr) && <Reveal><section className="panel mt"><h2><Icon name="layers" size={18} /> 사이트별 평점</h2><RatingCompare items={h.platforms} region={h.region} /></section></Reveal>}

      {faq.length > 0 && <section className="sec"><Reveal><div className="sec-h"><h2>예약 전에 자주 궁금해하는 내용</h2></div></Reveal>
        <div className="faq-grid">{faq.map((item) => <article className="faq-card" key={item.q}><h3>{item.q}</h3><p>{item.a}</p></article>)}</div>
      </section>}

      {related.length > 0 && <section className="sec"><Reveal><div className="sec-h"><h2>{destinationOf(h).name} 내 다른 숙소 · 가까운 순</h2></div></Reveal><div className="grid">{related.map((item, index) => <HotelCard key={item.hotel.slug} h={item.hotel} i={index} distanceKm={item.distance} />)}</div></section>}

      <div className="cta-bar"><div><b>{h.name_ko}</b><span>예약은 Expedia에서 이어져요</span></div>
        <a className="btn primary" href={h.affiliate_url} target="_blank" rel="sponsored noopener noreferrer">Expedia에서 가격 보기 <Icon name="arrow" size={18} /></a></div>
    </main>
  );
}
