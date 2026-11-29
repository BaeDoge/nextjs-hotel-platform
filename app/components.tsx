import type { Hotel, PlatformRating } from "@/lib/data";
const hue = (s: string) => [...s].reduce((a, c) => a + c.charCodeAt(0), 0) % 360;
export const Cover = ({ h }: { h: Hotel }) =>
  h.hero_image ? <img className="cover" src={h.hero_image} alt={h.name_ko} /> :
  <div className="cover" style={{ background: `linear-gradient(140deg,hsl(${hue(h.slug)} 35% 78%),hsl(${(hue(h.slug) + 40) % 360} 40% 38%))` }} />;
const KS = { yes: "한국어 응대 확인", partial: "한국어 일부 가능", unknown: "한국어 응대 미확인" };
export const Badge = ({ h }: { h: Hotel }) => <span className={`badge ${h.korean_service}`}>{KS[h.korean_service]}</span>;
export const Gap = ({ v }: { v: number | null }) => v === null ? <span className="gap none">-</span> : <span className={`gap ${v >= 0 ? "up" : "down"}`}>{v > 0 ? "+" : ""}{v.toFixed(1)}</span>;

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

const NAME: Record<string, string> = { expedia: "Expedia", booking: "Booking.com", trip: "Trip.com", agoda: "Agoda", tripadvisor: "Tripadvisor", klook: "Klook",
  rakuten: "Rakuten Travel", jalan: "Jalan", myrealtrip: "마이리얼트립", google: "Google", yeogi: "여기어때", yanolja: "야놀자" };
// 플랫폼별 평점 보드: 한 눈금(10점 만점 환산) 위에 플랫폼마다 전체(원) / 한국인(마름모)을 놓는다
export function PlatformBoard({ items }: { items: PlatformRating[] }) {
  const rows = items.filter((p) => p.rating_all || p.rating_kr)
    .sort((a, b) => Number(b.rating_all ?? b.rating_kr) - Number(a.rating_all ?? a.rating_kr));
  if (!rows.length) return null;
  const vals = rows.flatMap((p) => [p.rating_all, p.rating_kr].filter(Boolean).map(Number));
  const lo = Math.min(6, Math.floor(Math.min(...vals))), X0 = 176, X1 = 600, H = 56, T = 34;
  const x = (v: number) => X0 + ((Math.min(10, Math.max(lo, v)) - lo) / (10 - lo)) * (X1 - X0);
  const ticks = Array.from({ length: 10 - lo + 1 }, (_, i) => lo + i);
  return (
    <div className="boardwrap">
      <svg className="board" viewBox={`0 0 660 ${T + rows.length * H + 6}`} role="img" aria-label="플랫폼별 평점 비교">
        {ticks.map((t) => (
          <g key={t}><line className="grid" x1={x(t)} x2={x(t)} y1={T - 8} y2={T + rows.length * H} /><text className="tick" x={x(t)} y={T - 14} textAnchor="middle">{t}</text></g>
        ))}
        {rows.map((p, i) => {
          const y = T + i * H + H / 2, a0 = p.rating_all ? Number(p.rating_all) : null, k = p.rating_kr && (!p.rating_all || (p.count_kr ?? 0) >= 20) ? Number(p.rating_kr) : null,
            a = k && p.sample_all ? Number(p.sample_all) : a0;   // 한국인 비교 행은 같은 표본의 전체 평균을 원으로 표시
          const n = p.sample_n || p.count_all;
          const cnt = a && k ? `같은 표본 ${n}건, 한국인 ${p.count_kr}건${a0 && p.sample_all ? ` (공식 ${a0.toFixed(1)})` : ""}` : a && p.count_kr ? `표본 ${n}건, 한국인 ${p.count_kr}건(부족)` : `${(p.count_all || p.count_kr || 0).toLocaleString()}건`;
          const rank = [a0 && p.pct_all != null ? `전체 상위 ${Math.max(1, 100 - p.pct_all)}%` : null, k && p.pct_kr != null ? `한국인 상위 ${Math.max(1, 100 - p.pct_kr)}%` : null].filter(Boolean).join(", ");
          return (
            <g key={p.platform}>
              <text className="pname" x={0} y={y - 9}>{NAME[p.platform] ?? p.platform}</text>
              <text className="pcnt" x={0} y={y + 8}>{cnt}</text>
              {rank && <text className="prank" x={0} y={y + 23}>{rank}</text>}
              {a && k && <line className="blink" x1={x(a)} x2={x(k)} y1={y} y2={y} />}
              {a && <><circle className="dot" cx={x(a)} cy={y} r="8" /><text className="val" x={x(a) + (k && k > a ? -14 : 14)} y={y + 5} textAnchor={k && k > a ? "end" : "start"}>{a.toFixed(1)}</text></>}
              {k && <><rect className="dia" x={x(k) - 7} y={y - 7} width="14" height="14" transform={`rotate(45 ${x(k)} ${y})`} /><text className="val k" x={x(k) + (a && a > k ? -14 : 14)} y={y + 5} textAnchor={a && a > k ? "end" : "start"}>{k.toFixed(1)}</text></>}
            </g>
          );
        })}
      </svg>
      <p className="legend"><span><i className="lg all" />전체 투숙객</span><span><i className="lg kr" />한국인 (한국 플랫폼 포함)</span></p>
    </div>
  );
}
