import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getHotels } from "@/lib/data";
import { BAD_LINE, CHECKLIST, GOOD_LINE, pname, satisfaction, topAspects } from "@/lib/insights";
import { SITE_URL, abs } from "@/lib/site";
import { Gallery } from "../../ui/Gallery";
import { KeywordChips, SatisfactionBar } from "../../ui/Charts";
import { HotelCard } from "../../ui/HotelCard";
import { Icon } from "../../ui/Icon";
import { MapEmbed } from "../../ui/MapEmbed";
import { Reveal, Ring } from "../../ui/motion";

export const revalidate = 3600;
export async function generateStaticParams() { return (await getHotels()).map((h) => ({ slug: h.slug })); }

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const h = (await getHotels()).find((x) => x.slug === slug);
  if (!h) return {};
  const sat = satisfaction(h);
  const description = sat ? `${h.name_ko} 한국인 후기 ${h.analysis?.n_used}건 분석: ${sat.satisfied}%가 만족했어요. 칭찬과 아쉬운 점, 위치를 한눈에 확인하세요.` : `${h.name_ko} 한국인 후기와 위치를 정리했어요.`;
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
  const sat = satisfaction(h), an = h.analysis, near = h.facts?.nearby, am = h.facts?.amenities, { praise, gripe } = topAspects(h);
  const station = near?.stations?.[0];
  const kp = (h.platforms ?? []).find((p) => p.rating_kr && !p.rating_all && (p.count_kr ?? 0) >= 30);
  const yes = CHECKLIST.filter((c) => am?.[c.key] === true);
  const nearChips = ([["convenience", "편의점", "400m"], ["drugstore", "드럭스토어·약국", "600m"], ["supermarket", "슈퍼마켓", "600m"]] as const).filter(([k]) => (near?.counts?.[k] ?? 0) > 0);
  const rated = (h.platforms ?? []).filter((p) => p.rating_all || p.rating_kr).sort((a, b) => Number(b.rating_all ?? b.rating_kr) - Number(a.rating_all ?? a.rating_kr));
  const imgs = h.images?.length ? h.images : h.hero_image ? [h.hero_image] : [];
  const related = all.filter((x) => x.slug !== h.slug).slice(0, 3);
  const faq = [
    { q: `${h.name_ko} 한국인 후기는 어떤가요?`, a: sat ? `한국인 후기 ${an?.n_used?.toLocaleString()}건을 분석한 결과 ${sat.satisfied}%가 만족했고 ${sat.dissatisfied}%는 불만족이었어요.` : `한국인 후기를 분석하고 있어요.` },
    ...(station ? [{ q: `${h.name_ko}에서 가까운 역은 어디인가요?`, a: `${station.name}역까지 도보 약 ${station.walk_min}분(약 ${station.meters}m)이에요. (OpenStreetMap 기준)` }] : []),
    ...(am && "korean_staff" in am ? [{ q: `${h.name_ko}은 한국어 응대가 가능한가요?`, a: am.korean_staff ? "숙소 정보에 한국어가 지원 언어로 표시돼 있어요." : "숙소 정보에 한국어는 지원 언어로 표시돼 있지 않아요." }] : []),
    { q: `${h.name_ko}은 어디서 예약하나요?`, a: "아래 예약 버튼을 누르면 Expedia 예약 페이지로 이동해요. 가격과 객실은 날짜에 따라 달라지니 예약 화면에서 확인하세요." },
  ];
  const ld = {
    "@context": "https://schema.org", "@type": "Hotel", name: h.name_ko, alternateName: h.name_en, url: `${SITE_URL}/hotels/${h.slug}`,
    image: imgs.slice(0, 5).map(abs), address: { "@type": "PostalAddress", addressLocality: h.area, addressCountry: "JP" },
    ...(h.lat != null && h.lng != null ? { geo: { "@type": "GeoCoordinates", latitude: h.lat, longitude: h.lng } } : {}),
  };
  const crumbs = { "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: [
    { "@type": "ListItem", position: 1, name: "Stay-at", item: SITE_URL }, { "@type": "ListItem", position: 2, name: h.name_ko, item: `${SITE_URL}/hotels/${h.slug}` }] };
  return (
    <main className="wrap detail">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify([ld, crumbs]) }} />
      <Link href="/#explore" className="back"><Icon name="back" size={16} /> 목록으로</Link>
      <Reveal><Gallery images={imgs} alt={h.name_ko} /></Reveal>

      <Reveal>
        <section className="d-head">
          <div>
            <div className="chips">{h.verdict && <span className={`chip ${h.verdict.tone}`}>{h.verdict.label}</span>}<span className="chip plain">{h.area}</span>{h.stars ? <span className="chip plain">{h.stars}성급</span> : null}</div>
            <h1>{h.name_ko} <span className="h1s">한국인 후기 분석</span></h1>
            <p className="sub">{h.name_en}</p>
            <p className="sum">{sat ? `한국인 후기 ${an?.n_used?.toLocaleString()}건 중 ${sat.satisfied}%가 만족했어요.` : kp ? `${pname(kp.platform)} 한국인 평점 ${Number(kp.rating_kr).toFixed(1)}점 (${(kp.count_kr ?? 0).toLocaleString()}명)` : "한국인 후기를 분석하고 있어요."}</p>
          </div>
          {sat && <div className="rings"><Ring value={sat.satisfied} max={100} decimals={0} suffix="%" size={132} stroke={11} label="한국인 만족" /></div>}
        </section>
      </Reveal>

      {an && sat ? (
        <Reveal><section className="panel key"><h2><Icon name="users" size={18} /> 한국인 후기 한눈에</h2>
          <SatisfactionBar s={sat} />
          <div className="pc">
            <div><h3>칭찬이 많은 점</h3>
              {praise.length ? <ul className="plist">{praise.map((a) => <li key={a.key} className="good"><b>{a.label}</b><span>{GOOD_LINE[a.key]}</span><em>{(a.sites ?? 0) >= 2 ? `${a.sites}개 사이트 공통` : `${a.pos}건`}</em></li>)}</ul> : <p className="mute">뚜렷한 칭찬 항목이 아직 없어요.</p>}</div>
            <div><h3>아쉬운 점</h3>
              {gripe.length ? <ul className="plist">{gripe.map((a) => <li key={a.key} className="warn"><b>{a.label}</b><span>{BAD_LINE[a.key]}</span><em>{(a.sites ?? 0) >= 2 ? `${a.sites}개 사이트 공통` : `${a.neg}건`}</em></li>)}</ul> : <p className="mute">눈에 띄는 불만 항목은 없었어요.</p>}</div>
          </div>
          <KeywordChips kw={{ pos: an.keywords.pos.slice(0, 8), neg: an.keywords.neg.slice(0, 8) }} />
          <p className="note mt">{an.sources.map((s) => `${s.label} ${s.n}건`).join(" · ")} 후기를 키워드로 분류한 경향이에요. 블로그·카페 글은 긍정 쪽으로 치우칠 수 있어요.</p>
        </section></Reveal>
      ) : (
        <Reveal><section className="panel"><h2><Icon name="users" size={18} /> 한국인 후기 한눈에</h2><p className="mute">한국인이 남긴 후기를 모아 분석하는 중이에요. 분석이 끝나면 만족도와 칭찬·아쉬운 점이 여기에 표시돼요.</p></section></Reveal>
      )}

      <div className="bento">
        {h.lat != null && h.lng != null && <Reveal className={yes.length || nearChips.length ? "b7" : "b12"}><section className="panel"><h2><Icon name="train" size={18} /> 위치</h2>
          <MapEmbed lat={h.lat} lng={h.lng} name={h.name_ko} />
          <p className="where">{h.facts?.place ?? h.area}{station ? ` · ${station.name}역 도보 약 ${station.walk_min}분` : ""}</p></section></Reveal>}
        {(yes.length > 0 || nearChips.length > 0) && <Reveal className="b5" delay={80}><section className="panel"><h2><Icon name="check" size={18} /> 알아두면 좋아요</h2>
          <div className="nchips">{yes.map((c) => <span key={c.key} className="nchip on"><Icon name={c.icon} size={14} /> {c.label}</span>)}</div>
          {nearChips.length > 0 && <div className="nchips mt">{nearChips.map(([k, l, r]) => <span key={k} className="nchip">{l} {near?.counts[k]}곳 <small>{r} 이내</small></span>)}</div>}
        </section></Reveal>}
      </div>

      {rated.length > 0 && <details className="more"><summary>사이트별 평점 보기</summary>
        <ul className="minirows">{rated.map((p) => <li key={p.platform}><span>{pname(p.platform)}</span><div className="bar"><i style={{ width: `${Number(p.rating_all ?? p.rating_kr) * 10}%` }} /></div><b>{Number(p.rating_all ?? p.rating_kr).toFixed(1)}</b></li>)}</ul>
        <p className="note">점수 기준이 사이트마다 달라 참고용이에요. 한국인 평가는 위의 후기 분석을 기준으로 봐주세요.</p></details>}

      <section className="sec"><Reveal><div className="sec-h"><h2>자주 묻는 질문</h2></div></Reveal>
        <div className="faq">{faq.map((f) => <details key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>)}</div></section>

      {related.length > 0 && <section className="sec"><Reveal><div className="sec-h"><h2>다른 숙소도 볼까요</h2></div></Reveal><div className="grid">{related.map((r, i) => <HotelCard key={r.slug} h={r} i={i} />)}</div></section>}

      <div className="cta-bar"><div><b>{h.name_ko}</b><span>예약은 Expedia에서 이어져요</span></div>
        <a className="btn primary" href={h.affiliate_url} target="_blank" rel="sponsored noopener noreferrer">Expedia에서 가격 보기 <Icon name="arrow" size={18} /></a></div>
    </main>
  );
}
