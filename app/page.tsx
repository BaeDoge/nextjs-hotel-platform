import Link from "next/link";
import { getHotels } from "@/lib/data";
import { satisfaction } from "@/lib/insights";
import { Explorer } from "./ui/Explorer";
import { Reveal, Ring } from "./ui/motion";
import { Icon } from "./ui/Icon";

export const revalidate = 3600;
const PLATFORMS = ["Expedia", "Booking.com", "Trip.com", "Agoda", "Google", "여기어때", "야놀자", "네이버 블로그"];
const STEPS = [
  { icon: "layers", t: "후기를 모아요", d: "여러 사이트와 네이버·구글의 한국어 후기를 모아요." },
  { icon: "users", t: "한국인 기준으로 읽어요", d: "만족과 불만족, 자주 나온 말을 정리해요." },
  { icon: "check", t: "예약 전 필요한 것만", d: "칭찬과 아쉬운 점, 위치를 한눈에 보여드려요." },
];

export default async function Home() {
  const hotels = await getHotels();
  const feat = [...hotels].sort((a, b) => (b.analysis?.satisfaction?.satisfied ?? -1) - (a.analysis?.satisfaction?.satisfied ?? -1) || (b.kr_index ?? -1) - (a.kr_index ?? -1))[0];
  const fs = feat ? satisfaction(feat) : null;
  return (
    <main>
      <section className="hero wrap">
        <div className="hero-copy">
          <span className="eyebrow"><Icon name="sparkle" size={14} /> Stay-at</span>
          <h1>한국인을 위한<br /><span className="gt">숙소 분석기</span></h1>
          <p className="lead">한국인이 남긴 후기를 모아 <b>만족했는지, 무엇이 좋고 아쉬웠는지</b>만 골라 보여드려요.</p>
          <div className="hero-cta"><Link href="#explore" className="btn primary">숙소 보기 <Icon name="arrow" size={18} /></Link></div>
        </div>
        <div className="hero-vis">
          {feat ? (
            <Link href={`/hotels/${feat.slug}`} className="feat">
              {feat.hero_image && <img src={feat.hero_image} alt={`${feat.name_ko} 사진`} referrerPolicy="no-referrer" />}
              <div className="feat-shade" />
              <div className="feat-b">
                <div><h2>{feat.name_ko}</h2><p>{feat.area}</p></div>
                {fs && <Ring value={fs.satisfied} max={100} decimals={0} suffix="%" size={84} stroke={8} label="한국인 만족" />}
              </div>
            </Link>
          ) : <div className="feat empty"><p>첫 숙소를 분석하면<br />여기에 나타나요</p></div>}
        </div>
      </section>

      <div className="marquee" aria-hidden="true"><div className="track">{[...PLATFORMS, ...PLATFORMS].map((p, i) => <span key={i}>{p}</span>)}</div></div>

      <section id="explore" className="wrap sec">
        <Reveal><div className="sec-h"><h2>숙소 분석</h2></div></Reveal>
        <Explorer hotels={hotels} />
      </section>

      <section id="how" className="wrap sec">
        <Reveal><div className="sec-h"><h2>이렇게 분석해요</h2></div></Reveal>
        <div className="steps s3">{STEPS.map((s, i) => <Reveal key={s.t} delay={i * 90}><div className="step"><span className="step-i"><Icon name={s.icon} size={22} /></span><b>{s.t}</b><p>{s.d}</p></div></Reveal>)}</div>
      </section>
    </main>
  );
}
