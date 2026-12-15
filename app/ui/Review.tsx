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
  if (!items.length) return <p className="mute">아직 반복해서 나타난 후기 주제가 없어요.</p>;

  const sentiment = items.filter((item) => item.mode === "sentiment");
  const incidents = items.filter((item) => item.mode === "incident");

  return (
    <div className="topic-insights-wrap">
      {sentiment.length > 0 && (
        <div className="topic-insights-grid">
          {sentiment.map((item) => (
            <article className={`topic-insight ${item.status}`} key={item.key}>
              <header className="topic-insight-head">
                <b>{item.label}</b>
                <span>{item.status === "good" ? "긍정 우세" : item.status === "warn" ? "부정 우세" : "평가 엇갈림"}</span>
              </header>
              <div className="topic-insight-bar" role="img" aria-label={`${item.label}: 긍정 ${item.posPct}%, 부정 ${item.negPct}%`}>
                <i className="positive" style={{ width: `${item.posPct}%` }} />
                <i className="negative" style={{ width: `${item.negPct}%` }} />
              </div>
              <div className="topic-insight-counts">
                <span className="positive-text">긍정 <b>{item.pos}건</b> · {item.posPct}%</span>
                <span className="negative-text">부정 <b>{item.neg}건</b> · {item.negPct}%</span>
              </div>
              <EvidenceList items={item.positiveEvidence} title="칭찬 후기 표현" />
              <EvidenceList items={item.negativeEvidence} title="아쉬움 후기 표현" />
            </article>
          ))}
        </div>
      )}

      {incidents.length > 0 && (
        <section className="incident-insights">
          <header className="incident-insights-title">
            <b>문제·불편 언급 빈도</b>
            <span>긍정 비율 대신 부정 경험이 나온 빈도로 표시</span>
          </header>
          <div className="incident-insights-list">
            {incidents.map((item) => {
              const rate = item.incidentRate ?? 0;
              const width = Math.min(100, (rate / 10) * 100);
              return (
                <article className="incident-insight" key={item.key}>
                  <div className="incident-insight-head">
                    <b>{item.label}</b>
                    <strong>{item.incidentCount ?? item.neg}건</strong>
                  </div>
                  <div className="incident-meter" role="img" aria-label={`${item.label} ${rate.toFixed(1)}${item.incidentIsReviewCount ? "%" : "건"}`}>
                    <i style={{ width: `${width}%` }} />
                  </div>
                  <p>
                    {item.incidentIsReviewCount
                      ? `한국인 후기 ${item.baseReviews ?? 0}건 중 ${item.incidentCount ?? item.neg}건 · ${rate.toFixed(1)}%`
                      : `분석 후기 100건당 ${rate.toFixed(1)}회 언급`}
                  </p>
                </article>
              );
            })}
          </div>
        </section>
      )}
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
