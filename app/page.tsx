import Link from "next/link";
import { getHotels, gapOf } from "@/lib/data";
import { Cover, Badge, Gap, GapMeter } from "./components";
export const revalidate = 3600;
export default async function Home() {
  const hotels = (await getHotels()).sort((a, b) => (gapOf(b) ?? -99) - (gapOf(a) ?? -99));
  return (
    <main className="wrap">
      <header className="hero">
        <h1>오사카 호텔,<br />한국인은 몇 점 줬나</h1>
        <p>전체 평점과 한국인 평점을 한 줄에 놓고, 차이가 큰 호텔부터 보여드려요.</p>
        <div className="legend"><span><i className="lg all" />전체 평점</span><span><i className="lg kr" />한국인 평점</span></div>
      </header>
      <section aria-label="호텔 목록">
        {hotels.map((h) => {
          const g = gapOf(h);
          return (
            <Link key={h.slug} href={`/hotels/${h.slug}`} className="row">
              <Cover h={h} />
              <div className="info"><h2>{h.name_ko}</h2><p>{h.area}, {h.stars ? `${h.stars}성급` : "호텔"}</p><Badge h={h} /></div>
              <div className="mid">
                {g !== null ? <><GapMeter all={h.rating_all} kr={h.rating_kr} />
                  <p className="nums">전체 {h.rating_all.toFixed(1)} ({h.count_all.toLocaleString()}건) / 한국인 {h.rating_kr.toFixed(1)} ({h.count_kr.toLocaleString()}건)</p></>
                  : <p className="nums">한국인 평점을 수집하고 있어요</p>}
              </div>
              <div><Gap v={g} />{h.basis === "cross" && g !== null && <span className="basis">플랫폼 평균 비교</span>}</div>
            </Link>
          );
        })}
      </section>
    </main>
  );
}
