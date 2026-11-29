import Link from "next/link";
import { getHotels, gapOf, type Hotel } from "@/lib/data";
import { Cover, Badge, Gap, GapMeter } from "./components";
export const revalidate = 3600;
const PER = 20;
const TABS = [["all", "전체"], ["good", "한국인이 좋아한 숙소"], ["bad", "한국인 평가가 낮은 숙소"]] as const;

function Row({ h }: { h: Hotel }) {
  const g = gapOf(h);
  return (
    <Link href={`/hotels/${h.slug}`} className="row">
      <Cover h={h} />
      <div className="info">
        <h2>{h.name_ko}{h.kr_tier === "good" && <span className="tier good">한국인 호평</span>}{h.kr_tier === "bad" && <span className="tier bad">한국인 평가 낮음</span>}</h2>
        <p>{h.area}{h.stars ? `, ${h.stars}성급` : ""}</p><Badge h={h} />
      </div>
      <div className="mid">
        {g !== null ? <><GapMeter all={h.rating_all} kr={h.rating_kr} />
          <p className="nums">전체 {h.rating_all.toFixed(1)} ({h.count_all.toLocaleString()}건) / 한국인 {h.rating_kr.toFixed(1)} ({h.count_kr.toLocaleString()}건)</p></>
          : <p className="nums">한국인 평점을 수집하고 있어요</p>}
      </div>
      <div><Gap v={g} />{h.basis === "cross" && g !== null && <span className="basis">플랫폼 평균 비교</span>}</div>
    </Link>
  );
}

export default async function Home({ searchParams }: { searchParams: Promise<{ view?: string; q?: string; page?: string }> }) {
  const { view = "all", q = "", page = "1" } = await searchParams;
  const all = await getHotels();
  const tiered = all.some((h) => h.kr_tier);
  const count = (t: string) => all.filter((h) => h.kr_tier === t).length;
  const needle = q.trim().toLowerCase();
  let list = all.filter((h) => !needle || `${h.name_ko} ${h.name_en} ${h.area}`.toLowerCase().includes(needle));
  if (view === "good" || view === "bad") list = list.filter((h) => h.kr_tier === view);
  list = [...list].sort((a, b) => view === "bad" ? (a.kr_index ?? 999) - (b.kr_index ?? 999)
    : tiered ? (b.kr_index ?? -1) - (a.kr_index ?? -1) : (gapOf(b) ?? -99) - (gapOf(a) ?? -99));
  const pages = Math.max(1, Math.ceil(list.length / PER)), cur = Math.min(Math.max(1, Number(page) || 1), pages);
  const href = (v: string, p = 1) => `/?${new URLSearchParams({ ...(needle ? { q } : {}), view: v, page: String(p) })}`;
  return (
    <main className="wrap">
      <header className="hero">
        <h1>오사카 호텔,<br />한국인은 몇 점 줬나</h1>
        <p>플랫폼마다 점수 기준이 달라서, 같은 플랫폼 안에서 한국인과 전체를 나눠 보고 다른 숙소와 비교한 순위로 보여드려요.</p>
        <div className="legend"><span><i className="lg all" />전체 평점</span><span><i className="lg kr" />한국인 평점</span></div>
      </header>
      <div className="bar2">
        <nav className="tabs" aria-label="보기 방식">
          {TABS.map(([v, label]) => <Link key={v} href={href(v)} className={view === v ? "on" : ""}>{label}{v !== "all" && tiered ? ` ${count(v)}` : ""}</Link>)}
        </nav>
        <form action="/" method="get" className="search"><input name="q" defaultValue={q} placeholder="숙소 이름 검색" aria-label="숙소 이름 검색" /><input type="hidden" name="view" value={view} /><button type="submit">검색</button></form>
      </div>
      <p className="notice">숙소 {all.length}곳{list.length !== all.length ? `, 현재 ${list.length}곳` : ""}{!tiered ? " · 숙소가 8곳 이상 모이면 \"좋아한/낮은\" 분류가 켜져요." : ""}</p>
      <section aria-label="호텔 목록">{list.slice((cur - 1) * PER, cur * PER).map((h) => <Row key={h.slug} h={h} />)}</section>
      {list.length === 0 && <p className="notice">조건에 맞는 숙소가 없어요.</p>}
      {pages > 1 && <nav className="pager" aria-label="페이지">
        {cur > 1 && <Link href={href(view, cur - 1)}>이전</Link>}<span>{cur} / {pages}</span>{cur < pages && <Link href={href(view, cur + 1)}>다음</Link>}
      </nav>}
    </main>
  );
}
