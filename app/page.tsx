import Link from "next/link";
import { getHotels } from "@/lib/data";
import { Explorer } from "./ui/Explorer";
import { CountUp, Reveal, Ring } from "./ui/motion";
import { Icon } from "./ui/Icon";

export const revalidate = 3600;
const PLATFORMS = ["Expedia", "Booking.com", "Trip.com", "Agoda", "Tripadvisor", "Google", "여기어때", "야놀자", "Rakuten Travel", "Klook"];
const STEPS = [
  { icon: "link", t: "링크 하나로 시작", d: "Expedia 숙소 링크만 넣으면 사진과 기본 정보를 가져와요." },
  { icon: "layers", t: "여러 사이트에서 모아요", d: "Booking, Agoda, Trip.com, 여기어때 등 평점과 후기를 한곳에 모아요." },
  { icon: "users", t: "한국인 기준으로 읽어요", d: "같은 사이트 안에서 한국인과 전체를 나눠, 점수 기준 차이를 걷어내요." },
  { icon: "sparkle", t: "예약 전 체크 포인트", d: "한국어 응대, 조식, 욕조 같은 확인 항목과 인사이트를 정리해드려요." },
];

export default async function Home() {
  const hotels = await getHotels();
  const feat = [...hotels].sort((a, b) => (b.kr_index ?? -1) - (a.kr_index ?? -1) || b.rating_kr - a.rating_kr)[0];
  const pl = new Set(hotels.flatMap((h) => (h.platforms ?? []).filter((p) => p.rating_all || p.rating_kr).map((p) => p.platform))).size;
  const reviews = hotels.reduce((s, h) => s + (h.platforms ?? []).reduce((a, p) => a + (p.count_all ?? 0) + (p.rating_all ? 0 : p.count_kr ?? 0), 0), 0);
  const krReviews = hotels.reduce((s, h) => s + (h.platforms ?? []).reduce((a, p) => a + (p.count_kr ?? 0), 0), 0);
  const stats: [number, string, string][] = [[hotels.length, "분석한 숙소", "곳"], [reviews, "모은 후기", "건"], [krReviews, "한국인 후기", "건"], [pl, "연동한 플랫폼", "곳"]];
  return (
    <main>
      <section className="hero wrap">
        <div className="hero-copy">
          <span className="eyebrow"><Icon name="sparkle" size={14} /> Stay-at · 숙소 분석기</span>
          <h1>한국인을 위한<br /><span className="gt">숙소 분석기</span></h1>
          <p className="lead">여러 예약 사이트의 평점과 후기를 한곳에 모아, <b>한국인은 어떻게 평가했는지</b>와 예약 전에 확인할 점을 한눈에 보여드려요.</p>
          <div className="hero-cta"><Link href="#explore" className="btn primary">숙소 분석 보기 <Icon name="arrow" size={18} /></Link><Link href="#how" className="btn ghost">어떻게 분석하나요</Link></div>
        </div>
        <div className="hero-vis">
          {feat ? (
            <Link href={`/hotels/${feat.slug}`} className="feat">
              {feat.hero_image && <img src={feat.hero_image} alt={`${feat.name_ko} 사진`} referrerPolicy="no-referrer" />}
              <div className="feat-shade" />
              <span className="feat-tag">분석 예시</span>
              <div className="feat-b">
                <div><h2>{feat.name_ko}</h2><p>{feat.area}{feat.verdict ? ` · ${feat.verdict.label}` : ""}</p></div>
                <Ring value={feat.rating_kr || feat.rating_all} size={84} stroke={8} label={feat.rating_kr ? "한국인" : "전체"} tone={feat.rating_kr ? "kr" : "all"} />
              </div>
            </Link>
          ) : <div className="feat empty"><p>첫 숙소를 분석하면<br />여기에 나타나요</p></div>}
          <div className="float f1"><Icon name="users" size={16} /> 한국인 vs 전체</div>
          <div className="float f2"><Icon name="chart" size={16} /> 플랫폼별 점수</div>
        </div>
      </section>

      <div className="marquee" aria-hidden="true"><div className="track">{[...PLATFORMS, ...PLATFORMS].map((p, i) => <span key={i}>{p}</span>)}</div></div>

      <Reveal className="wrap"><div className="stats">{stats.map(([v, l, u]) => <div key={l} className="stat"><b><CountUp value={v} /><small>{u}</small></b><span>{l}</span></div>)}</div></Reveal>

      <section id="explore" className="wrap sec">
        <Reveal><div className="sec-h"><h2>숙소 분석</h2><p>한국인 평가와 전체 평가를 같은 플랫폼 안에서 비교했어요.</p></div></Reveal>
        <Explorer hotels={hotels} />
      </section>

      <section id="how" className="wrap sec">
        <Reveal><div className="sec-h"><h2>이렇게 분석해요</h2><p>사이트마다 점수 기준이 달라서, 숫자를 그대로 섞지 않아요.</p></div></Reveal>
        <div className="steps">{STEPS.map((s, i) => <Reveal key={s.t} delay={i * 90}><div className="step"><span className="step-i"><Icon name={s.icon} size={22} /></span><b>{s.t}</b><p>{s.d}</p></div></Reveal>)}</div>
      </section>
    </main>
  );
}
