import Link from "next/link";
import type { Hotel } from "@/lib/data";
import { satisfaction, topAspects } from "@/lib/insights";
import { Ring } from "./motion";

export function HotelCard({ h, i = 0, distanceKm }: { h: Hotel; i?: number; distanceKm?: number | null }) {
  const sat = satisfaction(h), { praise, gripe, mixed } = topAspects(h);
  return (
    <Link href={`/hotels/${h.slug}`} className="card" style={{ animationDelay: `${Math.min(i, 10) * 70}ms` }}>
      <div className="card-img">
        {h.hero_image ? <img src={h.hero_image} alt={`${h.name_ko} 대표 사진`} referrerPolicy="no-referrer" loading={i < 3 ? "eager" : "lazy"} decoding="async" /> : <div className="ph" />}
        <div className="card-shade" />
        <div className="card-top">{h.verdict && <span className={`chip ${h.verdict.tone}`}>{h.verdict.label}</span>}</div>
        {sat && <div className="card-ring"><Ring value={sat.satisfied} max={100} decimals={0} suffix="%" size={66} stroke={6} label="만족" /></div>}
      </div>
      <div className="card-b">
        <h3>{h.name_ko}</h3>
        <p className="en">{h.region}{h.stars ? ` · ${h.stars}성급` : ""}{distanceKm != null ? ` · 현재 숙소에서 ${distanceKm < 10 ? distanceKm.toFixed(1) : Math.round(distanceKm)}km` : ""}</p>
        {sat ? (
          <div className="pills">
            <span className="pill">후기 {h.analysis?.n_used}건 기준</span>
            {praise[0] && <span className="pill good">칭찬 · {praise[0].label}</span>}
            {gripe[0] && <span className="pill warn">아쉬움 · {gripe[0].label}</span>}
            {mixed[0] && <span className="pill">평가 엇갈림 · {mixed[0].label}</span>}
          </div>
        ) : <p className="soon-t">한국인 후기를 분석하고 있어요</p>}
      </div>
    </Link>
  );
}
