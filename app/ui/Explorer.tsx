"use client";
import { useMemo, useState } from "react";
import type { Hotel } from "@/lib/data";
import { gapOf } from "@/lib/insights";
import { HotelCard } from "./HotelCard";
import { Icon } from "./Icon";

type View = "all" | "good" | "bad";
type Sort = "kr" | "gap" | "reviews" | "name";
const TABS: [View, string][] = [["all", "전체"], ["good", "한국인이 좋아한 숙소"], ["bad", "한국인 평가가 낮은 숙소"]];
const total = (h: Hotel) => (h.platforms ?? []).reduce((s, p) => s + (p.count_all ?? 0) + (p.count_kr ?? 0), 0);

export function Explorer({ hotels }: { hotels: Hotel[] }) {
  const [view, setView] = useState<View>("all");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<Sort>("kr");
  const [shown, setShown] = useState(12);
  const tiered = hotels.some((h) => h.kr_tier);
  const n = (t: string) => hotels.filter((h) => h.kr_tier === t).length;
  const list = useMemo(() => {
    const k = q.trim().toLowerCase();
    let l = hotels.filter((h) => (!k || `${h.name_ko} ${h.name_en} ${h.area}`.toLowerCase().includes(k)) && (view === "all" || h.kr_tier === view));
    const score = (h: Hotel) => (h.kr_index ?? -1) * 100 + (h.rating_kr || 0);
    l = [...l].sort((a, b) => sort === "name" ? a.name_ko.localeCompare(b.name_ko, "ko") : sort === "gap" ? (gapOf(b) ?? -9) - (gapOf(a) ?? -9)
      : sort === "reviews" ? total(b) - total(a) : view === "bad" ? score(a) - score(b) : score(b) - score(a));
    return l;
  }, [hotels, q, view, sort]);
  const soon = hotels.length < 6 ? 3 - Math.min(hotels.length, 2) : 0;
  return (
    <div>
      <div className="toolbar">
        <div className="seg" role="tablist" aria-label="보기 방식">
          {TABS.map(([v, label]) => (
            <button key={v} role="tab" aria-selected={view === v} className={view === v ? "on" : ""} disabled={v !== "all" && !tiered} onClick={() => { setView(v); setShown(12); }}>
              {label}{v !== "all" && tiered ? <em>{n(v)}</em> : null}
            </button>
          ))}
        </div>
        <div className="tools">
          <label className="search"><Icon name="search" size={18} /><input value={q} onChange={(e) => { setQ(e.target.value); setShown(12); }} placeholder="숙소 이름으로 검색" aria-label="숙소 이름 검색" /></label>
          <select value={sort} onChange={(e) => setSort(e.target.value as Sort)} aria-label="정렬">
            <option value="kr">한국인 평가 높은 순</option><option value="gap">한국인이 더 후한 순</option><option value="reviews">후기 많은 순</option><option value="name">이름 순</option>
          </select>
        </div>
      </div>
      <p className="notice">숙소 {hotels.length}곳{list.length !== hotels.length ? ` 중 ${list.length}곳` : ""}{!tiered ? " · 8곳 이상 모이면 \"한국인이 좋아한/평가가 낮은\" 분류가 켜져요" : ""}</p>
      <div className="grid">
        {list.slice(0, shown).map((h, i) => <HotelCard key={h.slug} h={h} i={i} />)}
        {view === "all" && !q && Array.from({ length: soon }).map((_, i) => (
          <div key={i} className="card soon" aria-hidden="true"><div className="card-img shimmer" /><div className="card-b"><div className="sk w60" /><div className="sk w40" /><p className="soon-t">다음 숙소를 분석하고 있어요</p></div></div>
        ))}
      </div>
      {list.length === 0 && <p className="empty">조건에 맞는 숙소가 없어요. 다른 검색어를 써보세요.</p>}
      {shown < list.length && <div className="more"><button className="btn ghost" onClick={() => setShown((s) => s + 12)}>숙소 더 보기 ({list.length - shown}곳)</button></div>}
    </div>
  );
}
