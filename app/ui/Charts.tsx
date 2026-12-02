type Sat = { satisfied: number; neutral: number; dissatisfied: number };

// 만족 / 보통 / 불만족 비율 막대
export function SatisfactionBar({ s }: { s: Sat }) {
  return (
    <div className="sat">
      <div className="sat-bar" role="img" aria-label={`만족 ${s.satisfied}%, 보통 ${s.neutral}%, 불만족 ${s.dissatisfied}%`}>
        <i className="g" style={{ width: `${s.satisfied}%` }} /><i className="n" style={{ width: `${s.neutral}%` }} /><i className="b" style={{ width: `${s.dissatisfied}%` }} />
      </div>
      <div className="sat-leg"><span><i className="g" />만족 <b>{s.satisfied}%</b></span><span><i className="n" />보통 <b>{s.neutral}%</b></span><span><i className="b" />불만족 <b>{s.dissatisfied}%</b></span></div>
    </div>
  );
}

// 자주 나온 말: 칭찬(초록) / 아쉬움(주황), 많이 나올수록 크게
export function KeywordChips({ kw }: { kw: { pos: { word: string; count: number }[]; neg: { word: string; count: number }[] } }) {
  const max = Math.max(1, ...kw.pos.map((k) => k.count), ...kw.neg.map((k) => k.count));
  const chip = (cls: string) => (k: { word: string; count: number }) => <span key={k.word} className={`kwc ${cls}`} style={{ fontSize: 13 + Math.round((k.count / max) * 7) }}>{k.word}<sup>{k.count}</sup></span>;
  return (
    <div className="kw">
      {kw.pos.length > 0 && <div><h3>칭찬 키워드</h3><div className="kwl">{kw.pos.map(chip("pos"))}</div></div>}
      {kw.neg.length > 0 && <div><h3>아쉬움 키워드</h3><div className="kwl">{kw.neg.map(chip("neg"))}</div></div>}
    </div>
  );
}
