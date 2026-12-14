import type { PlatformRating, Topic } from "@/lib/data";
import { pname } from "@/lib/insights";
import type { TopicInsight } from "@/lib/insights";
import { Icon } from "./Icon";

const ST = { good: "긍정 우세", mixed: "평가 엇갈림", warn: "부정 우세" } as const;
const ICON: Record<string, string> = { noise: "ban", water: "bath", parking: "train", elevator: "elevator", bugs: "alert", clean: "sparkle", checkin: "clock", luggage: "luggage", wifi: "wifi", aircon: "snow", bed: "bath", smell: "alert" };

export function CoreGrid({ items }: { items: (Topic & { status: "good" | "mixed" | "warn" })[] }) {
  return (
    <div className="core">
      {items.map((t) => (
        <div key={t.key} className={`core-t ${t.status}`}>
          <div className="core-h"><Icon name={ICON[t.key] ?? "info"} size={18} /><b>{t.label}</b><span>{ST[t.status]}</span></div>
          <div className="core-bar" aria-hidden="true"><i className="g" style={{ width: `${(t.pos / Math.max(1, t.pos + t.neg)) * 100}%` }} /><i className="b" style={{ width: `${(t.neg / Math.max(1, t.pos + t.neg)) * 100}%` }} /></div>
          <small>한국인 언급 {t.mentions}건 · 긍정 {t.pos} · 부정 {t.neg}</small>
        </div>
      ))}
    </div>
  );
}

function EvidenceList({ items, title }: { items: { src: string; text: string }[]; title: string }) {
  if (!items.length) return null;
  return (
    <div className="topic-evidence">
      <small>{title}</small>
      {items.slice(0, 2).map((item, index) => <q key={`${item.src}-${index}`}>{item.text}<span> — {pname(item.src)}</span></q>)}
    </div>
  );
}

export function TopicInsights({ items }: { items: TopicInsight[] }) {
  if (!items.length) return <p className="mute">비교할 만큼 반복된 한국인 평가 항목이 아직 없어요.</p>;
  const hasEvidence = items.some((item) => item.positiveEvidence.length || item.negativeEvidence.length);
  return (
    <div className="topic-insights-wrap">
      {!hasEvidence && <p className="note">현재 저장된 숙소 데이터에는 후기 항목별 집계만 있어요. 실제 한국어 후기 표현은 근거 문구 수집이 적용된 데이터부터 함께 보여드려요.</p>}
      <div className="topic-insights-grid">
      {items.map((item) => (
        <article className={`topic-insight ${item.status}`} key={item.key}>
          <header className="topic-insight-head">
            <div><b>{item.label}</b><small>한국인 언급 {item.mentions}건</small></div>
            <span>{ST[item.status]}</span>
          </header>
          <div className="topic-insight-bar" role="img" aria-label={`${item.label}: 긍정 ${item.posPct}%, 부정 ${item.negPct}%`}>
            <i className="positive" style={{ width: `${item.posPct}%` }} />
            <i className="negative" style={{ width: `${item.negPct}%` }} />
          </div>
          <div className="topic-insight-counts">
            <span className="positive-text">긍정 {item.pos}건 <b>{item.posPct}%</b></span>
            <span className="negative-text">부정 {item.neg}건 <b>{item.negPct}%</b></span>
          </div>
          <p className="topic-insight-note">긍·부정이 분류된 {item.pos + item.neg}건 기준{item.unclassified > 0 ? ` · 감정 분류가 어려운 언급 ${item.unclassified}건` : ""}</p>
          <EvidenceList items={item.positiveEvidence} title="한국인 긍정 후기 표현" />
          <EvidenceList items={item.negativeEvidence} title="한국인 부정 후기 표현" />
        </article>
      ))}
      </div>
    </div>
  );
}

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
