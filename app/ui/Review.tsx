import type { PlatformRating } from "@/lib/data";
import { pname } from "@/lib/insights";
import type { Topic } from "@/lib/data";
import { Icon } from "./Icon";

const ST = { good: "좋아요", mixed: "보통", warn: "주의" } as const;
const ICON: Record<string, string> = { noise: "ban", water: "bath", parking: "train", elevator: "elevator", bugs: "alert", clean: "sparkle", checkin: "clock", luggage: "luggage", wifi: "wifi", aircon: "snow", bed: "bath", smell: "alert" };

// 숙박 핵심 체크 타일: 후기에서 자주 나온 항목의 긍/부정
export function CoreGrid({ items }: { items: (Topic & { status: "good" | "mixed" | "warn" })[] }) {
  return (
    <div className="core">
      {items.map((t) => (
        <div key={t.key} className={`core-t ${t.status}`}>
          <div className="core-h"><Icon name={ICON[t.key] ?? "info"} size={18} /><b>{t.label}</b><span>{ST[t.status]}</span></div>
          <div className="core-bar" aria-hidden="true"><i className="g" style={{ width: `${(t.pos / t.mentions) * 100}%` }} /><i className="b" style={{ width: `${(t.neg / t.mentions) * 100}%` }} /></div>
          <small>후기 {t.mentions}건 언급 · 긍정 {t.pos} · 부정 {t.neg}</small>
        </div>
      ))}
    </div>
  );
}

// 사이트별 평점: 같은 사이트의 지역 평균과 비교 (축은 6~10점)
export function RatingCompare({ items, region }: { items: PlatformRating[]; region: string }) {
  const rows = items.filter((p) => p.rating_all || p.rating_kr).sort((a, b) => Number(b.rating_all ?? b.rating_kr) - Number(a.rating_all ?? a.rating_kr));
  const pos = (v: number) => Math.max(0, Math.min(100, ((v - 6) / 4) * 100));
  const any = rows.some((p) => (!p.rating_all && p.rating_kr ? p.peer_avg_kr : p.peer_avg_all) != null);
  return (
    <div className="rc">
      {rows.map((p) => {
        const krOnly = !p.rating_all && !!p.rating_kr, v = Number(p.rating_all ?? p.rating_kr), avg = krOnly ? p.peer_avg_kr : p.peer_avg_all, n = krOnly ? p.peer_n_kr : p.peer_n_all;
        const d = avg != null ? +(v - avg).toFixed(1) : null;
        return (
          <div className="rc-r" key={p.platform}>
            <span className="rc-n">{pname(p.platform)}{krOnly && <small>한국 투숙객</small>}</span>
            <div className="rc-bar" title={avg != null ? `${region} 같은 사이트 평균 ${avg.toFixed(1)} (${n}곳)` : undefined}><i style={{ width: `${pos(v)}%` }} />{avg != null && <u style={{ left: `${pos(avg)}%` }} />}</div>
            <b>{v.toFixed(1)}</b>
            {d != null ? <em className={d >= 0 ? "up" : "down"}>{d > 0 ? "+" : ""}{d.toFixed(1)}</em> : <em />}
          </div>
        );
      })}
      <p className="note">{any ? `노란 선은 ${region}에서 분석한 숙소들의 같은 사이트 평균이고, 오른쪽 숫자는 그 평균과의 차이예요.` : `${region} 숙소가 3곳 이상 모이면 같은 사이트 평균과 비교해 보여드려요.`} 막대는 6~10점 구간이에요. 사이트마다 점수 기준이 달라 같은 사이트 안에서만 비교해요.</p>
    </div>
  );
}
