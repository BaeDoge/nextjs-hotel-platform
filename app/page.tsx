import Link from "next/link";
import { getHotels } from "@/lib/data";
import { satisfaction } from "@/lib/insights";
import { COMING_SOON, COUNTRY_KO, flag, groupHotels } from "@/lib/regions";
import { Reveal, Ring } from "./ui/motion";
import { Icon } from "./ui/Icon";

export const revalidate = 3600;
const PLATFORMS = ["Expedia", "Booking.com", "Trip.com", "Agoda", "Google", "여기어때", "야놀자", "네이버 블로그"];
const STEPS = [
  { icon: "layers", t: "숙소 정보를 모아요", d: "Expedia 숙소 정보와 여러 예약 플랫폼에서 확인 가능한 평점·후기를 모아요." },
  { icon: "users", t: "한국인 리뷰를 따로 살펴요", d: "한국인 투숙객으로 확인되는 후기에서 만족·불만족과 항목별 평가를 나눠요." },
  { icon: "check", t: "예약 전 핵심을 보여드려요", d: "청결·객실·조식·시설 등 실제 후기에서 나온 긍정·부정 비율을 정리해요." },
];

export default async function Home() {
  const hotels = await getHotels();
  const groups = groupHotels(hotels);
  const feat = [...hotels].sort((a, b) => (b.analysis?.satisfaction?.satisfied ?? -1) - (a.analysis?.satisfaction?.satisfied ?? -1))[0];
  const fs = feat ? satisfaction(feat) : null;
  const soon = COMING_SOON.map((c) => ({ ...c, name: COUNTRY_KO[c.cc] ?? c.cc, has: groups.find((g) => g.cc === c.cc) }));
  return (
    <main>
      <section className="hero wrap">
        <div className="hero-copy">
          <span className="eyebrow"><Icon name="sparkle" size={14} /> Stay-at</span>
          <h1>한국인을 위한<br /><span className="gt">숙소 분석기</span></h1>
          <p className="lead">여러 플랫폼의 평점과 <b>한국인 투숙객 후기를 바탕으로 만족도와 예약 전에 확인할 점</b>을 먼저 정리해드려요.</p>
          <div className="hero-cta"><Link href="#destinations" className="btn primary">여행지 고르기 <Icon name="arrow" size={18} /></Link></div>
        </div>
        <div className="hero-vis">
          {feat ? (
            <Link href={`/hotels/${feat.slug}`} className="feat">
              {feat.hero_image && <img src={feat.hero_image} alt={`${feat.name_ko} 사진`} referrerPolicy="no-referrer" />}
              <div className="feat-shade" />
              <div className="feat-b"><div><h2>{feat.name_ko}</h2><p>{feat.region}</p></div>
                {fs && <Ring value={fs.satisfied} max={100} decimals={0} suffix="%" size={84} stroke={8} label="한국인 만족" />}</div>
            </Link>
          ) : <div className="feat empty"><p>첫 숙소를 분석하면<br />여기에 나타나요</p></div>}
        </div>
      </section>

      <div className="marquee" aria-hidden="true"><div className="track">{[...PLATFORMS, ...PLATFORMS].map((p, i) => <span key={i}>{p}</span>)}</div></div>

      <section id="destinations" className="wrap sec">
        <Reveal><div className="sec-h"><h2>어디로 떠나세요?</h2><p>나라를 고르고, 지역을 고르면 숙소 분석을 볼 수 있어요.</p></div></Reveal>
        <div className="dest">
          {groups.map((g, i) => (
            <Reveal key={g.cc} delay={i * 80}>
              <div className="dcard">
                <Link href={`/${g.cc}`} className="dtop"><span className="flag">{flag(g.cc)}</span><div><b>{g.country}</b><small>지역 {g.regions.length}곳 · 숙소 {g.regions.reduce((s, r) => s + r.hotels.length, 0)}곳</small></div><Icon name="arrow" size={18} /></Link>
                <div className="dregions">
                  {g.regions.map((r) => <Link key={r.slug} href={`/${g.cc}/${r.slug}`} className="dchip">{r.name}<em>{r.hotels.length}</em></Link>)}
                  {(COMING_SOON.find((c) => c.cc === g.cc)?.regions ?? []).filter((n) => !g.regions.some((r) => r.subregions.some((s) => s.name === n))).map((n) => <span key={n} className="dchip soon">{n}<em>곧</em></span>)}
                </div>
              </div>
            </Reveal>
          ))}
          {soon.filter((c) => !c.has).map((c) => (
            <Reveal key={c.cc}><div className="dcard soon"><div className="dtop"><span className="flag">{flag(c.cc)}</span><div><b>{c.name}</b><small>준비 중</small></div></div>
              <div className="dregions">{c.regions.map((n) => <span key={n} className="dchip soon">{n}<em>곧</em></span>)}</div></div></Reveal>
          ))}
        </div>
      </section>

      <section id="how" className="wrap sec">
        <Reveal><div className="sec-h"><h2>이렇게 분석해요</h2></div></Reveal>
        <div className="steps s3">{STEPS.map((s, i) => <Reveal key={s.t} delay={i * 90}><div className="step"><span className="step-i"><Icon name={s.icon} size={22} /></span><b>{s.t}</b><p>{s.d}</p></div></Reveal>)}</div>
      </section>
    </main>
  );
}
