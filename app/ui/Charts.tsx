type Sat = { satisfied: number; mixed?: number; neutral: number; dissatisfied: number };

// 만족 / 보통 / 불만족 비율 막대
export function SatisfactionBar({ s }: { s: Sat }) {
  return (
    <div className="sat">
      <div className="sat-bar" role="img" aria-label={`만족 ${s.satisfied}%, 복합 ${s.mixed ?? 0}%, 보통 ${s.neutral}%, 불만족 ${s.dissatisfied}%`}>
        <i className="g" style={{ width: `${s.satisfied}%` }} /><i className="m" style={{ width: `${s.mixed ?? 0}%` }} /><i className="n" style={{ width: `${s.neutral}%` }} /><i className="b" style={{ width: `${s.dissatisfied}%` }} />
      </div>
      <div className="sat-leg"><span><i className="g" />만족 <b>{s.satisfied}%</b></span><span><i className="m" />복합 <b>{s.mixed ?? 0}%</b></span><span><i className="n" />보통 <b>{s.neutral}%</b></span><span><i className="b" />불만족 <b>{s.dissatisfied}%</b></span></div>
    </div>
  );
}

// 일반적인 감탄·평가 표현은 제외하고, 숙소 특징을 구체적으로 설명하는 단어만 시각화한다.
const KEYWORD_STOPWORDS = new Set([
  "좋아요", "만족", "추천", "최고", "강추", "아쉬워요", "별로", "실망", "불만",
]);

export function KeywordCloud({ kw }: { kw: { pos: { word: string; count: number }[]; neg: { word: string; count: number }[] } }) {
  const select = (items: { word: string; count: number }[]) =>
    items.filter((item) => !KEYWORD_STOPWORDS.has(item.word)).slice(0, 8);

  const groups = [
    { key: "pos", title: "칭찬 표현", items: select(kw.pos), className: "positive" },
    { key: "neg", title: "아쉬움 표현", items: select(kw.neg), className: "negative" },
  ];

  return (
    <section className="keyword-cloud" aria-label="한국인 후기에서 자주 나온 구체적인 표현">
      <header className="keyword-cloud-title">후기에서 자주 나온 표현</header>
      <div className="keyword-cloud-groups">
        {groups.filter((group) => group.items.length > 0).map((group) => {
          const max = Math.max(1, ...group.items.map((item) => item.count));
          return (
            <div className="keyword-cloud-group" key={group.key}>
              <h3 className={group.className}>{group.title}</h3>
              <div className="keyword-cloud-bubbles">
                {group.items.map((item) => {
                  const weight = item.count / max;
                  return (
                    <span
                      className={`keyword-bubble ${group.className}`}
                      key={item.word}
                      style={{ fontSize: `${14 + weight * 6}px`, paddingInline: `${10 + weight * 5}px` }}
                      title={`${item.word}: ${item.count}회`}
                    >
                      <b>{item.word}</b>
                      <small>{item.count}</small>
                    </span>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
