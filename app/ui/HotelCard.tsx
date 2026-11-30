import Link from "next/link";
import type { Hotel } from "@/lib/data";
import { gapOf } from "@/lib/insights";
import { Ring } from "./motion";
import { Icon } from "./Icon";

export function HotelCard({ h, i = 0 }: { h: Hotel; i?: number }) {
  const g = gapOf(h), np = (h.platforms ?? []).filter((p) => p.rating_all || p.rating_kr).length;
  return (
    <Link href={`/hotels/${h.slug}`} className="card" style={{ animationDelay: `${Math.min(i, 10) * 70}ms` }}>
      <div className="card-img">
        {h.hero_image ? <img src={h.hero_image} alt={`${h.name_ko} 대표 사진`} referrerPolicy="no-referrer" loading={i < 3 ? "eager" : "lazy"} decoding="async" /> : <div className="ph" />}
        <div className="card-shade" />
        <div className="card-top">
          {h.verdict && <span className={`chip ${h.verdict.tone}`}>{h.verdict.label}</span>}
          {h.kr_tier === "good" && <span className="chip kr">한국인 호평</span>}
          {h.kr_tier === "bad" && <span className="chip warn">평가 낮음</span>}
        </div>
        <div className="card-ring"><Ring value={h.rating_kr || h.rating_all} size={66} stroke={6} tone={h.rating_kr ? "kr" : "all"} /></div>
      </div>
      <div className="card-b">
        <h3>{h.name_ko}</h3>
        <p className="en">{h.name_en} · {h.area}{h.stars ? ` · ${h.stars}성급` : ""}</p>
        <div className="cmp">
          <div className="cmp-r"><span>한국인</span><div className="bar kr"><i style={{ width: `${Math.min(100, h.rating_kr * 10)}%` }} /></div><b>{h.rating_kr ? h.rating_kr.toFixed(1) : "수집 중"}</b></div>
          <div className="cmp-r"><span>전체</span><div className="bar"><i style={{ width: `${Math.min(100, h.rating_all * 10)}%` }} /></div><b>{h.rating_all ? h.rating_all.toFixed(1) : "-"}</b></div>
        </div>
        <div className="card-f">
          <span><Icon name="layers" size={14} /> 플랫폼 {np}곳 분석</span>
          {g !== null && <span className={g >= 0 ? "up" : "down"}>{g > 0 ? "+" : ""}{g.toFixed(1)}</span>}
        </div>
      </div>
    </Link>
  );
}
