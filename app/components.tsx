import type { Hotel } from "@/lib/data";
const hue = (s: string) => [...s].reduce((a, c) => a + c.charCodeAt(0), 0) % 360;
export const Cover = ({ h }: { h: Hotel }) =>
  h.hero_image ? <img className="cover" src={h.hero_image} alt={h.name_ko} /> :
  <div className="cover" style={{ background: `linear-gradient(140deg,hsl(${hue(h.slug)} 35% 78%),hsl(${(hue(h.slug) + 40) % 360} 40% 38%))` }} />;
const KS = { yes: "한국어 응대 확인", partial: "한국어 일부 가능", unknown: "한국어 응대 미확인" };
export const Badge = ({ h }: { h: Hotel }) => <span className={`badge ${h.korean_service}`}>{KS[h.korean_service]}</span>;
export const Gap = ({ v }: { v: number }) => <span className={`gap ${v >= 0 ? "up" : "down"}`}>{v > 0 ? "+" : ""}{v.toFixed(1)}</span>;

// 시그니처: 6~10점 눈금 위에 전체(속 빈 원)와 한국인(채운 마름모)을 겹쳐 놓고 둘 사이를 잇는다
export function GapMeter({ all, kr }: { all: number; kr: number }) {
  const x = (v: number) => 4 + ((Math.min(10, Math.max(6, v)) - 6) / 4) * 92;
  return (
    <svg className="meter" viewBox="0 0 100 14" role="img" aria-label={`전체 ${all.toFixed(1)}점, 한국인 ${kr.toFixed(1)}점`}>
      <line x1="4" x2="96" y1="7" y2="7" className="axis" />
      {[6, 7, 8, 9, 10].map((t) => <line key={t} x1={x(t)} x2={x(t)} y1="5" y2="9" className="axis" />)}
      <line x1={x(all)} x2={x(kr)} y1="7" y2="7" className="link" />
      <circle cx={x(all)} cy="7" r="2.6" className="all" />
      <rect x={x(kr) - 2.4} y="4.6" width="4.8" height="4.8" transform={`rotate(45 ${x(kr)} 7)`} className="kr" />
    </svg>
  );
}
export function NationBars({ nations }: { nations: Hotel["nations"] }) {
  const max = Math.max(...nations.map((n) => n.count));
  return (
    <ul className="nations">
      {[...nations].sort((a, b) => b.count - a.count).map((n) => (
        <li key={n.country} className={n.country === "대한민국" ? "me" : ""}>
          <span className="nm">{n.country}</span>
          <span className="bar"><i style={{ width: `${(n.count / max) * 100}%` }} /></span>
          <span className="ct">{n.count.toLocaleString()}건</span><span className="av">{n.avg.toFixed(1)}</span>
        </li>
      ))}
    </ul>
  );
}
export function PriceLine({ prices }: { prices: Hotel["prices"] }) {
  const v = prices.map((p) => p.krw), lo = Math.min(...v), hi = Math.max(...v);
  const pts = v.map((y, i) => `${(i / (v.length - 1)) * 300},${70 - ((y - lo) / (hi - lo || 1)) * 60}`).join(" ");
  const med = [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)], cur = v[v.length - 1];
  const pct = Math.round(((cur - med) / med) * 100);
  return (
    <div>
      <svg viewBox="0 0 300 80" className="price"><polyline points={pts} /><circle cx="300" cy={70 - ((cur - lo) / (hi - lo || 1)) * 60} r="4" /></svg>
      <p className="pnote">최근 30일 중앙값 {med.toLocaleString()}원, 지금 {cur.toLocaleString()}원 ({pct <= 0 ? `${-pct}% 저렴` : `${pct}% 비쌈`}, 세금·서비스료 포함 1박)</p>
    </div>
  );
}
