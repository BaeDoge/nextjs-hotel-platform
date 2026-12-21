"use client";

import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { pname } from "@/lib/insights";

type Evidence = { src: string; text: string; lang?: string; translated?: boolean };

export type DrilldownItem = {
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
  positiveEvidence: Evidence[];
  negativeEvidence: Evidence[];
  mixedEvidence: Evidence[];
};

function langLabel(lang?: string, translated?: boolean) {
  if (translated) return "한국어 번역";
  const source = ({ ko: "한국어", en: "영어", ja: "일본어", other: "외국어" } as Record<string, string>)[lang ?? ""] ?? "원문 일부";
  return `${source} 원문`;
}

function EvidenceList({ items, title }: { items: Evidence[]; title: string }) {
  if (!items.length) return null;
  return (
    <section className="topic-evidence">
      <small>{title}</small>
      {items.slice(0, 10).map((item, index) => (
        <blockquote className="review-example" key={`${item.src}-${index}`}>
          <q>{item.text}</q>
          <footer><span>{pname(item.src)}</span><span>{langLabel(item.lang, item.translated)}</span></footer>
        </blockquote>
      ))}
    </section>
  );
}

export function TopicDrilldownModal({ item, cohort, baseReviews }: {
  item: DrilldownItem;
  cohort: string;
  baseReviews: number;
}) {
  const [open, setOpen] = useState(false);
  const titleId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const reviewMentions = item.reviewMentions ?? item.mentions;
  const reviewPos = item.reviewPos ?? item.pos;
  const reviewNeg = item.reviewNeg ?? item.neg;
  const hasEvidence = item.positiveEvidence.length + item.negativeEvidence.length + item.mixedEvidence.length > 0;

  useEffect(() => {
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    closeRef.current?.focus();
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
      triggerRef.current?.focus();
    };
  }, [open]);

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        className="topic-drilldown-trigger"
        aria-label={`${item.label} 상세 분석 보기`}
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => setOpen(true)}
      >
        <span>상세 분석 보기</span>
        <span className="topic-drilldown-trigger-meta">관련 후기 {reviewMentions.toLocaleString()}건 <b aria-hidden="true">↗</b></span>
      </button>

      {open && typeof document !== "undefined" ? createPortal(
open && (
        <div
          className="topic-modal-backdrop"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setOpen(false);
          }}
        >
          <section className="topic-modal" role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}>
            <header className="topic-modal-head">
              <div>
                <small>REVIEW DETAIL</small>
                <h2 id={titleId}>{item.label} 상세 분석</h2>
              </div>
              <button ref={closeRef} className="topic-modal-close" type="button" aria-label="상세 분석 닫기" onClick={() => setOpen(false)}>×</button>
            </header>
            <div className="topic-modal-body">
              <p className="topic-modal-intro">
                {cohort} 후기 {baseReviews.toLocaleString()}건 중 {reviewMentions.toLocaleString()}건에서 ‘{item.label}’을 언급했어요.
              </p>
              <div className="topic-modal-counts">
                <span className="positive-text">긍정 의견 <b>{reviewPos.toLocaleString()}건</b></span>
                <span className="negative-text">부정 의견 <b>{reviewNeg.toLocaleString()}건</b></span>
              </div>
              {hasEvidence ? (
                <div className="topic-modal-examples">
                  <EvidenceList items={item.positiveEvidence} title="긍정 후기 샘플" />
                  <EvidenceList items={item.negativeEvidence} title="부정 후기 샘플" />
                  <EvidenceList items={item.mixedEvidence} title="평가가 엇갈린 후기 샘플" />
                </div>
              ) : (
                <p className="review-detail-empty">저장된 후기 예시는 없지만, 분류된 의견 수와 비율은 위에서 확인할 수 있어요.</p>
              )}
              <p className="review-privacy-note">후기 원문은 개인정보를 줄인 짧은 예시만 표시합니다.</p>
            </div>
          </section>
        </div>
        , document.body
      ) : null}
    </>
  );
}
