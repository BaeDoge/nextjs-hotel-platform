import type { Hotel, PlatformRating } from "@/lib/data";
import { koCountry, isKr, pname, type Trust } from "@/lib/insights";

// 전체(원) vs 한국인(마름모)을 한 눈금에: 같은 표본 안에서만 비교
export function GapMeter({ all, kr }: { all: number; kr: number }) {
  const x = (v: number) => 4 + ((Math.min(10, Math.max(6, v)) - 6) / 4) * 92;
  return (
    <svg className="meter" viewBox="0 0 100 16" role="img" aria-label={`전체 ${all.toFixed(1)}점, 한국인 ${kr.toFixed(1)}점`}>
      <defs><linearGradient id="gm" x1="0" x2="1"><stop offset="0" stopColor="#6c8cff" /><stop offset="1" stopColor="#ff7ac6" /></linearGradient></defs>
      <line x1="4" x2="96" y1="8" y2="8" className="m-axis" />
      {[6, 7, 8, 9, 10].map((t) => <g key={t}><line x1={x(t)} x2={x(t)} y1="6" y2="10" className="m-axis" /><text x={x(t)} y="15.5" textAnchor="middle" className="m-tick">{t}</text></g>)}
      <line x1={x(all)} x2={x(kr)} y1="8" y2="8" stroke="url(#gm)" strokeWidth="2" strokeLinecap="round" />
      <circle cx={x(all)} cy="8" r="2.8" className="m-all" />
      <rect x={x(kr) - 2.5} y="5.5" width="5" height="5" rx="1" transform={`rotate(45 ${x(kr)} 8)`} fill="url(#gm)" />
    </svg>
  );
}

// 플랫폼별 평점 보드
export function PlatformBoard({ items }: { items: PlatformRating[] }) {
  const rows = items.filter((p) => p.rating_all || p.rating_kr).sort((a, b) => Number(b.rating_all ?? b.rating_kr) - Number(a.rating_all ?? a.rating_kr));
  if (!rows.length) return null;
  const vals = rows.flatMap((p) => [p.rating_all, p.rating_kr].filter(Boolean).map(Number));
  const lo = Math.min(6, Math.floor(Math.min(...vals))), X0 = 190, X1 = 610, H = 58, T = 36;
  const x = (v: number) => X0 + ((Math.min(10, Math.max(lo, v)) - lo) / (10 - lo)) * (X1 - X0);
  const ticks = Array.from({ length: 10 - lo + 1 }, (_, i) => lo + i);
  return (
    <div className="boardwrap">
      <svg className="board" viewBox={`0 0 660 ${T + rows.length * H + 6}`} role="img" aria-label="플랫폼별 평점 비교">
        <defs><linearGradient id="bk" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#6c8cff" /><stop offset="1" stopColor="#ff7ac6" /></linearGradient></defs>
        {ticks.map((t) => <g key={t}><line className="gl" x1={x(t)} x2={x(t)} y1={T - 8} y2={T + rows.length * H} /><text className="tick" x={x(t)} y={T - 14} textAnchor="middle">{t}</text></g>)}
        {rows.map((p, i) => {
          const y = T + i * H + H / 2, a0 = p.rating_all ? Number(p.rating_all) : null;
          const k = p.rating_kr && (!p.rating_all || (p.count_kr ?? 0) >= 20) ? Number(p.rating_kr) : null, a = k && p.sample_all ? Number(p.sample_all) : a0;
          const n = p.sample_n || p.count_all;
          const cnt = a && k ? `같은 표본 ${n}건, 한국인 ${p.count_kr}건${a0 && p.sample_all ? ` (공식 ${a0.toFixed(1)})` : ""}` : a && p.count_kr ? `표본 ${n}건, 한국인 ${p.count_kr}건(부족)` : `${(p.count_all || p.count_kr || 0).toLocaleString()}건`;
          const rank = [a0 && p.pct_all != null ? `전체 상위 ${Math.max(1, 100 - p.pct_all)}%` : null, k && p.pct_kr != null ? `한국인 상위 ${Math.max(1, 100 - p.pct_kr)}%` : null].filter(Boolean).join(", ");
          return (
            <g key={p.platform} className="brow" style={{ animationDelay: `${i * 70}ms` }}>
              <text className="pname" x={0} y={y - 9}>{pname(p.platform)}</text>
              <text className="pcnt" x={0} y={y + 8}>{cnt}</text>
              {rank && <text className="prank" x={0} y={y + 23}>{rank}</text>}
              {a && k && <line stroke="url(#bk)" strokeWidth="3" strokeLinecap="round" opacity=".55" x1={x(a)} x2={x(k)} y1={y} y2={y} />}
              {a && <><circle className="dot" cx={x(a)} cy={y} r="9" /><text className="val" x={x(a) + (k && k > a ? -15 : 15)} y={y + 5} textAnchor={k && k > a ? "end" : "start"}>{a.toFixed(1)}</text></>}
              {k && <><rect fill="url(#bk)" x={x(k) - 8} y={y - 8} width="16" height="16" rx="3" transform={`rotate(45 ${x(k)} ${y})`} /><text className="val k" x={x(k) + (a && a > k ? -15 : 15)} y={y + 5} textAnchor={a && a > k ? "end" : "start"}>{k.toFixed(1)}</text></>}
            </g>
          );
        })}
      </svg>
      <p className="legend"><span><i className="lg all" />전체 투숙객</span><span><i className="lg kr" />한국인 (한국 플랫폼 포함)</span></p>
    </div>
  );
}

// 투숙객 국적 도넛
const COLORS = ["#4fd1ff", "#a78bfa", "#ffb84d", "#ff7ac6", "#34e0a1", "#6f7aa0"];
export function Donut({ nations }: { nations: Hotel["nations"] }) {
  const tot = nations.reduce((s, n) => s + n.count, 0);
  if (!tot) return null;
  const sorted = [...nations].sort((a, b) => b.count - a.count), top = sorted.slice(0, 5), rest = sorted.slice(5);
  const items = [...top.map((n) => ({ name: koCountry(n.country), count: n.count, avg: n.avg, kr: isKr(n.country) })), ...(rest.length ? [{ name: "기타", count: rest.reduce((s, n) => s + n.count, 0), avg: 0, kr: false }] : [])];
  const R = 54, C = 2 * Math.PI * R, krShare = Math.round((nations.filter((n) => isKr(n.country)).reduce((s, n) => s + n.count, 0) / tot) * 100);
  let acc = 0, ci = 0;
  return (
    <div className="donut">
      <svg viewBox="0 0 140 140" role="img" aria-label="투숙객 국적 분포">
        <circle cx="70" cy="70" r={R} fill="none" stroke="rgba(255,255,255,.07)" strokeWidth="16" />
        {items.map((it, i) => {
          const len = (it.count / tot) * C, color = it.kr ? "url(#bk2)" : COLORS[ci++ % COLORS.length], off = -acc; acc += len;
          return <circle key={it.name} className="slice" cx="70" cy="70" r={R} fill="none" stroke={color} strokeWidth="16" strokeDasharray={`${Math.max(0, len - 2)} ${C}`} strokeDashoffset={off} transform="rotate(-90 70 70)" style={{ animationDelay: `${i * 90}ms` }} />;
        })}
        <defs><linearGradient id="bk2" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#6c8cff" /><stop offset="1" stopColor="#ff7ac6" /></linearGradient></defs>
        <text x="70" y="68" textAnchor="middle" className="d-big">{krShare}%</text><text x="70" y="84" textAnchor="middle" className="d-sub">한국인</text>
      </svg>
      <ul className="d-leg">
        {(() => { let c2 = 0; return items.map((it) => <li key={it.name}><i style={{ background: it.kr ? "linear-gradient(135deg,#6c8cff,#ff7ac6)" : COLORS[c2++ % COLORS.length] }} /><span>{it.name}</span><b>{Math.round((it.count / tot) * 100)}%</b>{it.avg > 0 && <em>{it.avg.toFixed(1)}점</em>}</li>); })()}
      </ul>
    </div>
  );
}

export function TrustGauge({ t }: { t: Trust }) {
  const on = Math.round(t.score / 20);
  return (
    <div className="trust">
      <div className="trust-h"><b>{t.level}</b><span>{t.score}/100</span></div>
      <div className="trust-bar" aria-hidden="true">{[0, 1, 2, 3, 4].map((i) => <i key={i} className={i < on ? "on" : ""} style={{ transitionDelay: `${i * 90}ms` }} />)}</div>
      <ul>{t.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
    </div>
  );
}

export function PriceLine({ prices }: { prices: Hotel["prices"] }) {
  const v = prices.map((p) => p.krw), lo = Math.min(...v), hi = Math.max(...v);
  const pts = v.map((y, i) => `${(i / (v.length - 1)) * 300},${70 - ((y - lo) / (hi - lo || 1)) * 60}`).join(" ");
  const med = [...v].sort((a, b) => a - b)[Math.floor(v.length / 2)], cur = v[v.length - 1], pct = Math.round(((cur - med) / med) * 100);
  return (
    <div>
      <svg viewBox="0 0 300 80" className="price"><polyline points={pts} /><circle cx="300" cy={70 - ((cur - lo) / (hi - lo || 1)) * 60} r="4" /></svg>
      <p className="pnote">최근 30일 중앙값 {med.toLocaleString()}원, 지금 {cur.toLocaleString()}원 ({pct <= 0 ? `${-pct}% 저렴` : `${pct}% 비쌈`}, 세금·서비스료 포함 1박)</p>
    </div>
  );
}
