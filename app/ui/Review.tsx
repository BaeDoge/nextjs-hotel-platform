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

function langLabel(lang?: string, translated?: boolean) {
  if (translated) return "한국어 번역";
  const source = ({ ko: "한국어", en: "영어", ja: "일본어", other: "외국어" } as Record<string, string>)[lang ?? ""] ?? "원문 일부";
  return `${source} 원문`;
}

function EvidenceList({ items, title }: { items: { src: string; text: string; lang?: string; translated?: boolean }[]; title: string }) {
  if (!items.length) return null;
  return (
    <div className="topic-evidence">
      <small>{title}</small>
      {items.slice(0, 10).map((item, index) => (
        <blockquote className="review-example" key={index}>
          <q>{item.text}</q>
          <footer><span>{pname(item.src)}</span><span>{langLabel(item.lang, item.translated)}</span></footer>
        </blockquote>
      ))}
    </div>
  );
}

type DrilldownItem = {
  key: string;
  label: string;
  mentions: number;
  pos: number;
  neg: number;
  reviewMentions?: number;
  reviewPos?: number;
  reviewNeg?: number;
  reviewMixed?: number;
  mixed?: number;
  positiveEvidence: { src: string; text: string; lang?: string; translated?: boolean }[];
  negativeEvidence: { src: string; text: string; lang?: string; translated?: boolean }[];
  mixedEvidence: { src: string; text: string; lang?: string; translated?: boolean }[];
};

function TopicDrilldown({ item, cohort, baseReviews }: { item: DrilldownItem; cohort: string; baseReviews: number }) {
  const reviewMentions = item.reviewMentions ?? item.mentions;
  const reviewPos = item.reviewPos ?? item.pos;
  const reviewNeg = item.reviewNeg ?? item.neg;
  const reviewMixed = item.reviewMixed ?? 0;
  return (
    <details className="topic-drilldown">
      <summary><span>상세 분석 보기</span><span>관련 후기 {reviewMentions}건</span></summary>
      <div className="topic-drilldown-body">
        <p>{cohort} 후기 {baseReviews.toLocaleString()}건 중 {reviewMentions.toLocaleString()}건에서 ‘{item.label}’을 언급했어요.</p>
        <div className="topic-drilldown-counts">
          <span className="positive-text">긍정 후기 <b>{reviewPos.toLocaleString()}건</b></span>
          <span className="mixed-text">복합 후기 <b>{reviewMixed.toLocaleString()}건</b></span>
          <span className="negative-text">부정 후기 <b>{reviewNeg.toLocaleString()}건</b></span>
        </div>
        <div className="topic-drilldown-examples">
          <EvidenceList items={item.positiveEvidence} title="긍정 후기 샘플" />
          <EvidenceList items={item.negativeEvidence} title="부정 후기 샘플" />
          <EvidenceList items={item.mixedEvidence} title="복합 후기 샘플" />
        </div>
      </div>
    </details>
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
              <div className="topic-insight-bar" role="img" aria-label={`${item.label}: 긍정 ${item.posPct}%, 복합 ${item.mixedPct}%, 부정 ${item.negPct}%`}>
                <i className="positive" style={{ width: `${item.posPct}%` }} />
                <i className="mixed" style={{ width: `${item.mixedPct}%` }} />
                <i className="negative" style={{ width: `${item.negPct}%` }} />
              </div>
              <div className="topic-insight-counts">
                <span className="positive-text">긍정 {item.pos}건 · {item.posPct}%</span>
                <span className="mixed-text">복합 {item.mixed}건 · {item.mixedPct}%</span>
                <span className="negative-text">부정 {item.neg}건 · {item.negPct}%</span>
              </div>
              <TopicDrilldown item={item} cohort="한국어" baseReviews={item.baseReviews ?? 0} />
            </article>
          ))}
        </div>
      )}

      {incidents.length > 0 && (
        <section className="incident-insights">
          <header className="incident-insights-title">
            <b>문제·불편 언급 빈도</b>
            <span>실제 부정 의견이 나온 후기 수</span>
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
                  <div className="incident-meter" role="img" aria-label={`${item.label} ${rate.toFixed(1)}%`}>
                    <i style={{ width: `${width}%` }} />
                  </div>
                  <p>한국어 후기 {item.baseReviews ?? 0}건 중 {item.incidentCount ?? item.neg}건 · {rate.toFixed(1)}%</p>
                  <TopicDrilldown item={item} cohort="한국어" baseReviews={item.baseReviews ?? 0} />
                </article>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}

export function OverallReviewInsights({ analysis }: { analysis: NonNullable<import("@/lib/data").Hotel["analysis"]> }) {
  const overall = analysis.classification_version === 2 ? analysis.overall : null;
  const topics = analysis.classification_version === 2 ? (analysis.topics ?? []).filter((topic) => topic.pos + topic.neg + (topic.mixed ?? 0) > 0).slice(0, 10) : [];
  const sources = [...(analysis.sources ?? [])].sort((a, b) => (b.collected_texts ?? b.n) - (a.collected_texts ?? a.n));
  const names: Record<string, string> = { ko: "한국어", en: "영어", ja: "일본어", other: "기타 언어" };
  return (
    <section className="panel mt overall-review-panel">
      <h2><Icon name="globe" size={18} /> 전 세계 투숙객 후기 분석</h2>
      <p className="mute">전체 언어 후기를 분석한 결과예요.</p>
      {overall ? (
        <>
          <p className="big-sat"><b>{overall.n.toLocaleString()}건</b> 중 <b className="gt">{overall.satisfied}%</b>가 만족했어요</p>
          <div className="topic-insight-bar" role="img" aria-label={`전체 후기 만족 ${overall.satisfied}%, 복합 ${overall.mixed ?? 0}%, 보통 ${overall.neutral}%, 불만족 ${overall.dissatisfied}%`}>
            <i className="positive" style={{ width: `${overall.satisfied}%` }} />
            <i className="mixed" style={{ width: `${overall.mixed ?? 0}%` }} />
            <i className="neutral" style={{ width: `${overall.neutral}%` }} />
            <i className="negative" style={{ width: `${overall.dissatisfied}%` }} />
          </div>
          <p className="note">만족 {overall.satisfied}% · 복합 {overall.mixed ?? 0}% · 보통 {overall.neutral}% · 불만족 {overall.dissatisfied}%</p>
        </>
      ) : <p className="mute">후기 감정 분석 결과가 아직 없어요.</p>}
      <div className="topic-summary">
        <h3>수집된 후기 언어</h3>
        <div className="rc">
          {Object.entries(analysis.langs ?? {}).sort((a, b) => b[1] - a[1]).map(([lang, count]) => (
            <div className="rc-r" key={lang}><span className="rc-n">{names[lang] ?? lang}</span><b>{count.toLocaleString()}건</b></div>
          ))}
        </div>
      </div>
      {topics.length > 0 && (
        <div className="topic-insights-grid">
          {topics.map((topic) => {
            const opinions = topic.pos + topic.neg + (topic.mixed ?? 0);
            const positive = opinions ? Math.round(topic.pos / opinions * 100) : 0;
            const mixed = opinions ? Math.round((topic.mixed ?? 0) / opinions * 100) : 0;
            const negative = Math.max(0, 100 - positive - mixed);
            const item: DrilldownItem = {
              key: topic.key, label: topic.label, mentions: topic.mentions, pos: topic.pos, neg: topic.neg, mixed: topic.mixed ?? 0,
              reviewMentions: topic.review_mentions ?? topic.mentions,
              reviewPos: topic.review_pos ?? topic.pos,
              reviewNeg: topic.review_neg ?? topic.neg,
              reviewMixed: topic.review_mixed ?? 0,
              positiveEvidence: analysis.evidence_positive?.[topic.key] ?? [],
              negativeEvidence: analysis.evidence?.[topic.key] ?? [],
              mixedEvidence: analysis.evidence_mixed?.[topic.key] ?? [],
            };
            return (
              <article className="topic-insight mixed" key={topic.key}>
                <header className="topic-insight-head"><b>{topic.label}</b><span>전체 언어 · {topic.mentions}회 언급</span></header>
                <div className="topic-insight-bar" role="img" aria-label={`${topic.label}: 긍정 ${positive}%, 복합 ${mixed}%, 부정 ${negative}%`}>
                  <i className="positive" style={{ width: `${positive}%` }} /><i className="mixed" style={{ width: `${mixed}%` }} /><i className="negative" style={{ width: `${negative}%` }} />
                </div>
                <div className="topic-insight-counts"><span className="positive-text">긍정 <b>{topic.pos}건</b></span><span className="mixed-text">복합 <b>{topic.mixed ?? 0}건</b></span><span className="negative-text">부정 <b>{topic.neg}건</b></span></div>
                <TopicDrilldown item={item} cohort="전체 언어" baseReviews={overall?.n ?? analysis.n} />
              </article>
            );
          })}
        </div>
      )}
      <div className="topic-summary">
        <h3>출처별 후기 수</h3>
        <div className="rc">
          {sources.map((source) => (
            <div className="rc-r" key={source.source}>
              <span className="rc-n">{source.label}</span>
              <b>{(source.collected_texts ?? source.n).toLocaleString()}건</b>
              <em>한국어 {source.ko ?? 0}건</em>
            </div>
          ))}
        </div>
      </div>
    </section>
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
