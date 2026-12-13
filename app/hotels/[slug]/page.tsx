import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getHotels } from "@/lib/data";
import { BAD_LINE, CHECKLIST, GOOD_LINE, coreTopics, fmtDate, issuesOf, koVsOverseas, pname, satisfaction, surroundings, topAspects } from "@/lib/insights";
import { SITE_URL, abs } from "@/lib/site";
import { Gallery } from "../../ui/Gallery";
import { KeywordChips, SatisfactionBar } from "../../ui/Charts";
import { HotelCard } from "../../ui/HotelCard";
import { HotelMap } from "../../ui/HotelMap";
import { Icon } from "../../ui/Icon";
import { Reveal, Ring } from "../../ui/motion";
import { CoreGrid, RatingCompare } from "../../ui/Review";

export const revalidate = 3600;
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
  const sat = satisfaction(h), an = h.analysis, ov = an?.overall, near = h.facts?.nearby, am = h.facts?.amenities;
  const { praise, gripe } = topAspects(h), core = coreTopics(h), issues = issuesOf(h), gaps = koVsOverseas(h), around = surroundings(h), trav = an?.travelers ?? [];
  const yes = CHECKLIST.filter((c) => am?.[c.key] === true);
  const kp = (h.platforms ?? []).find((p) => p.rating_kr && !p.rating_all && (p.count_kr ?? 0) >= 30);
  const imgs = h.images?.length ? h.images : h.hero_image ? [h.hero_image] : [];
  const sameRegion = all.filter((x) => x.country_code === h.country_code && x.region_slug === h.region_slug);
  const pins = sameRegion.filter((x) => x.lat != null && x.lng != null).map((x) => ({ slug: x.slug, name: x.name_ko, lat: x.lat as number, lng: x.lng as number, sat: satisfaction(x)?.satisfied ?? null }));
  const related = sameRegion.filter((x) => x.slug !== h.slug).slice(0, 3);
  const upd = fmtDate(h.updated_at), nUsed = an?.n_used ?? 0, lg = an?.langs ?? {};
  const faq = [
    { q: `${h.name_ko} 한국인 후기는 어떤가요?`, a: sat ? `한국인 후기 ${nUsed.toLocaleString()}건을 분석한 결과 ${sat.satisfied}%가 만족했고 ${sat.dissatisfied}%는 불만족이었어요.` : "한국인 후기를 분석하고 있어요." },
    ...core.shown.filter((t) => t.mentions >= 5).slice(0, 3).map((t) => ({ q: `${h.name_ko} ${t.label}은 어떤가요?`, a: `${t.status === "warn" ? BAD_LINE[t.key] : GOOD_LINE[t.key] ?? ""} (후기 ${t.mentions}건 중 긍정 ${t.pos}건, 부정 ${t.neg}건)` })),
    ...(near?.stations?.[0] ? [{ q: `${h.name_ko}에서 가까운 역은 어디인가요?`, a: `${near.stations[0].name}역까지 도보 약 ${near.stations[0].walk_min}분(약 ${near.stations[0].meters}m)이에요. (OpenStreetMap 기준)` }] : []),
    ...(am && "korean_staff" in am ? [{ q: `${h.name_ko}은 한국어 응대가 가능한가요?`, a: am.korean_staff ? "숙소 정보에 한국어가 지원 언어로 표시돼 있어요." : "숙소 정보에 한국어는 지원 언어로 표시돼 있지 않아요." }] : []),
    { q: `${h.name_ko}은 어디서 예약하나요?`, a: "아래 예약 버튼을 누르면 Expedia 예약 페이지로 이동해요. 가격과 객실은 날짜에 따라 달라지니 예약 화면에서 확인하세요." },
  ];
  const ld = {
    "@context": "https://schema.org", "@type": "Hotel", name: h.name_ko, alternateName: h.name_en, url: `${SITE_URL}/hotels/${h.slug}`,
    image: imgs.slice(0, 5).map(abs), address: { "@type": "PostalAddress", addressLocality: h.region, addressCountry: h.country_code.toUpperCase() },
    ...(h.lat != null && h.lng != null ? { geo: { "@type": "GeoCoordinates", latitude: h.lat, longitude: h.lng } } : {}),
  };
  const crumbs = { "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: [
    { "@type": "ListItem", position: 1, name: "Stay-at", item: SITE_URL }, { "@type": "ListItem", position: 2, name: h.country || h.country_code, item: `${SITE_URL}/${h.country_code}` },
    { "@type": "ListItem", position: 3, name: h.region, item: `${SITE_URL}/${h.country_code}/${h.region_slug}` }, { "@type": "ListItem", position: 4, name: h.name_ko, item: `${SITE_URL}/hotels/${h.slug}` }] };
  return (
    <main className="wrap detail">
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify([ld, crumbs]) }} />
      <Link href={`/${h.country_code}/${h.region_slug}`} className="back"><Icon name="back" size={16} /> {h.region} 숙소 목록</Link>
      <Reveal><Gallery images={imgs} alt={h.name_ko} /></Reveal>

      <Reveal>
        <section className="d-head">
          <div>
            <div className="chips">{h.verdict && <span className={`chip ${h.verdict.tone}`}>{h.verdict.label}</span>}<span className="chip plain">{h.region}</span>{h.stars ? <span className="chip plain">{h.stars}성급</span> : null}</div>
            <h1>{h.name_ko} <span className="h1s">한국인 후기 분석</span></h1>
            <p className="sub">{h.name_en}{upd && <small className="upd"> · 데이터 기준 {upd}</small>}</p>
            <p className="sum">{sat ? `한국인 후기 ${nUsed.toLocaleString()}건 중 ${sat.satisfied}%가 만족했어요.` : kp ? `${pname(kp.platform)} 한국인 평점 ${Number(kp.rating_kr).toFixed(1)}점 (${(kp.count_kr ?? 0).toLocaleString()}명)` : "한국인 후기를 분석하고 있어요."}</p>
          </div>
          {sat && <div className="rings"><Ring value={sat.satisfied} max={100} decimals={0} suffix="%" size={132} stroke={11} label="한국인 만족" /></div>}
        </section>
      </Reveal>

      {an && sat ? (
        <Reveal><section className="panel key"><h2><Icon name="users" size={18} /> 한국인 후기 한눈에</h2>
          <p className="big-sat"><b>{nUsed.toLocaleString()}건</b> 중 <b className="gt">{sat.satisfied}%</b>가 만족했어요</p>
          <SatisfactionBar s={sat} />
          <p className="note mt">분석한 후기 {an.n.toLocaleString()}건(한국어 {lg.ko ?? 0} · 영어 {lg.en ?? 0}){nUsed < 30 ? " · 한국어 후기가 적어 참고용이에요" : ""}{ov && ov.n >= 30 ? ` · 해외 투숙객 포함 전체 후기 ${ov.n.toLocaleString()}건 기준 만족 ${ov.satisfied}%` : ""}</p>
          <div className="pc">
            <div><h3>칭찬이 많은 점</h3>
              {praise.length ? <ul className="plist">{praise.map((a) => <li key={a.key} className="good"><b>{a.label}</b><span>{GOOD_LINE[a.key]}</span><em>{(a.sites ?? 0) >= 2 ? `${a.sites}개 사이트 공통` : `${a.pos}건`}</em></li>)}</ul> : <p className="mute">뚜렷한 칭찬 항목이 아직 없어요.</p>}</div>
            <div><h3>아쉬운 점</h3>
              {gripe.length ? <ul className="plist">{gripe.map((a) => <li key={a.key} className="warn"><b>{a.label}</b><span>{BAD_LINE[a.key]}</span><em>{(a.sites ?? 0) >= 2 ? `${a.sites}개 사이트 공통` : `${a.neg}건`}</em></li>)}</ul> : <p className="mute">눈에 띄는 불만 항목은 없었어요.</p>}</div>
          </div>
          <KeywordChips kw={{ pos: an.keywords.pos.slice(0, 8), neg: an.keywords.neg.slice(0, 8) }} />
          <p className="note mt">{an.sources.map((s) => `${s.label} ${s.n}건`).join(" · ")}. 후기 문장의 키워드로 분류한 경향이에요. 블로그·카페 글은 긍정 쪽으로 치우칠 수 있어요.</p>
        </section></Reveal>
      ) : (
        <Reveal><section className="panel"><h2><Icon name="users" size={18} /> 한국인 후기 한눈에</h2><p className="mute">한국인이 남긴 후기를 모아 분석하는 중이에요. 분석이 끝나면 만족도와 칭찬·단점이 여기에 표시돼요.</p></section></Reveal>
      )}

      {core.shown.length > 0 && <Reveal><section className="panel mt"><h2><Icon name="check" size={18} /> 숙박 핵심 체크</h2>
        <CoreGrid items={core.shown} />
        {core.unknown.length > 0 && <p className="note mt">후기에서 거의 언급되지 않은 항목: {core.unknown.join(", ")}</p>}</section></Reveal>}

      {issues.length > 0 && <Reveal><section className="panel mt danger"><h2><Icon name="alert" size={18} /> 예약 전에 알아둘 단점</h2>
        <ul className="issues">{issues.map((i) => <li key={i.key}><b>{i.label}</b><span>{i.line}</span><em>후기 {i.neg}건에서 언급 (해당 항목 언급의 {i.share}%){i.ko > 0 ? ` · 한국인 ${i.ko}건` : ""}</em>
          {i.evidence.length > 0 && <div className="evid">{i.evidence.map((e, k) => <q key={k}>{e.text}<small> — {pname(e.src)}</small></q>)}</div>}</li>)}</ul></section></Reveal>}

      {(trav.length > 0 || gaps.length > 0) && <Reveal><section className="panel mt"><h2><Icon name="users" size={18} /> 누가 어떻게 느꼈나</h2>
        {trav.length > 0 && <div className="nchips">{trav.map((t) => <span key={t.key} className="nchip on">{t.label} 후기 {t.n}건{t.satisfied != null ? ` · 만족 ${t.satisfied}%` : ""}</span>)}</div>}
        {gaps.length > 0 && <ul className="gaps">{gaps.map((g) => <li key={g}>{g}</li>)}</ul>}</section></Reveal>}

      <div className="bento">
        {pins.length > 0 && <Reveal className={yes.length || around.length ? "b7" : "b12"}><section className="panel"><h2><Icon name="train" size={18} /> 위치 <small className="mute">{h.facts?.place ?? h.region}</small></h2>
          <HotelMap pins={pins} current={h.slug} height={340} />
          <div className="mapfoot">{pins.length > 1 ? <span className="note">같은 지역의 다른 숙소도 함께 보여요</span> : <span />}{h.lat != null && h.lng != null && <a className="btn ghost" href={`https://www.google.com/maps/search/?api=1&query=${h.lat},${h.lng}`} target="_blank" rel="noopener noreferrer">Google 지도에서 열기</a>}</div></section></Reveal>}
        {(yes.length > 0 || around.length > 0) && <Reveal className="b5" delay={80}><section className="panel"><h2><Icon name="check" size={18} /> 알아두면 좋아요</h2>
          {around.length > 0 && <ul className="gaps">{around.map((a) => <li key={a}>{a}</li>)}</ul>}
          {yes.length > 0 && <div className="nchips mt">{yes.map((c) => <span key={c.key} className="nchip on"><Icon name={c.icon} size={14} /> {c.label}</span>)}</div>}
          {(h.facts?.checkin || h.facts?.checkout) && <p className="note mt">체크인 {h.facts?.checkin ?? "-"} · 체크아웃 {h.facts?.checkout ?? "-"}</p>}
          <p className="note">주변 정보는 OpenStreetMap, 시설은 Expedia 숙소 페이지 기준이에요.</p></section></Reveal>}
      </div>

      {h.platforms && h.platforms.some((p) => p.rating_all || p.rating_kr) && <Reveal><section className="panel mt"><h2><Icon name="layers" size={18} /> 사이트별 평점</h2><RatingCompare items={h.platforms} region={h.region} /></section></Reveal>}

      <section className="sec"><Reveal><div className="sec-h"><h2>자주 묻는 질문</h2></div></Reveal>
        <div className="faq">{faq.map((f) => <details key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>)}</div></section>

      {related.length > 0 && <section className="sec"><Reveal><div className="sec-h"><h2>{h.region}의 다른 숙소</h2></div></Reveal><div className="grid">{related.map((r, i) => <HotelCard key={r.slug} h={r} i={i} />)}</div></section>}

      <div className="cta-bar"><div><b>{h.name_ko}</b><span>예약은 Expedia에서 이어져요</span></div>
        <a className="btn primary" href={h.affiliate_url} target="_blank" rel="sponsored noopener noreferrer">Expedia에서 가격 보기 <Icon name="arrow" size={18} /></a></div>
    </main>
  );
}
