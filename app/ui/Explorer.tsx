"use client";
import { useMemo, useState } from "react";
import type { Hotel } from "@/lib/data";
import { HotelCard } from "./HotelCard";
import { Icon } from "./Icon";

type View = "all" | "good" | "bad";
const TABS: [View, string][] = [["all", "전체"], ["good", "한국인이 좋아한 숙소"], ["bad", "한국인 평가가 낮은 숙소"]];

export function Explorer({ hotels }: { hotels: Hotel[] }) {
  const [view, setView] = useState<View>("all");
  const [q, setQ] = useState("");
  const [shown, setShown] = useState(12);
  const tiered = hotels.some((h) => h.kr_tier);
  const list = useMemo(() => {
    const k = q.trim().toLowerCase();
    const score = (h: Hotel) => (h.analysis?.satisfaction?.satisfied ?? -1) * 1000 + (h.kr_index ?? -1);
    const l = hotels.filter((h) => (!k || `${h.name_ko} ${h.name_en} ${h.area}`.toLowerCase().includes(k)) && (view === "all" || h.kr_tier === view));
    return [...l].sort((a, b) => (view === "bad" ? score(a) - score(b) : score(b) - score(a)));
  }, [hotels, q, view]);
  return (
    <div>
      <div className="toolbar">
        <div className="seg" role="tablist" aria-label="보기 방식">
          {TABS.map(([v, label]) => (
            <button key={v} role="tab" aria-selected={view === v} className={view === v ? "on" : ""} disabled={v !== "all" && !tiered} onClick={() => { setView(v); setShown(12); }}>{label}</button>
          ))}
        </div>
        <label className="search"><Icon name="search" size={18} /><input value={q} onChange={(e) => { setQ(e.target.value); setShown(12); }} placeholder="숙소 이름으로 검색" aria-label="숙소 이름 검색" /></label>
      </div>
      <div className="grid mt">{list.slice(0, shown).map((h, i) => <HotelCard key={h.slug} h={h} i={i} />)}</div>
      {list.length === 0 && <p className="empty">조건에 맞는 숙소가 없어요.</p>}
      {shown < list.length && <div className="more"><button className="btn ghost" onClick={() => setShown((s) => s + 12)}>숙소 더 보기</button></div>}
    </div>
  );
}
