"use client";
import { useEffect, useState } from "react";

export function Gallery({ images, alt }: { images: string[]; alt: string }) {
  const [open, setOpen] = useState<number | null>(null);
  useEffect(() => {
    if (open === null) return;
    const n = images.length;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(null);
      if (e.key === "ArrowRight") setOpen((i) => (i === null ? i : (i + 1) % n));
      if (e.key === "ArrowLeft") setOpen((i) => (i === null ? i : (i - 1 + n) % n));
    };
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  }, [open, images.length]);
  if (!images.length) return <div className="gal-empty">사진을 준비하고 있어요</div>;
  const n = images.length;
  return (
    <>
      <div className={`gal n${Math.min(n, 5)}`}>
        {images.slice(0, 5).map((u, i) => (
          <button key={u} className={`gal-i i${i}`} onClick={() => setOpen(i)} aria-label={`사진 ${i + 1} 크게 보기`}>
            <img src={u} alt={`${alt} 사진 ${i + 1}`} referrerPolicy="no-referrer" loading={i === 0 ? "eager" : "lazy"} decoding="async" />
          </button>
        ))}
        <button className="gal-all" onClick={() => setOpen(0)}>사진 {n}장 모두 보기</button>
      </div>
      {open !== null && (
        <div className="lb" role="dialog" aria-modal="true" aria-label="사진 크게 보기" onClick={() => setOpen(null)}>
          <button className="lb-x" onClick={() => setOpen(null)} aria-label="닫기">✕</button>
          <button className="lb-n prev" onClick={(e) => { e.stopPropagation(); setOpen((open - 1 + n) % n); }} aria-label="이전 사진">‹</button>
          <img className="lb-img" src={images[open]} alt={`${alt} 사진 ${open + 1}`} referrerPolicy="no-referrer" onClick={(e) => e.stopPropagation()} />
          <button className="lb-n next" onClick={(e) => { e.stopPropagation(); setOpen((open + 1) % n); }} aria-label="다음 사진">›</button>
          <div className="lb-strip" onClick={(e) => e.stopPropagation()}>
            {images.map((u, i) => <button key={u} className={i === open ? "on" : ""} onClick={() => setOpen(i)} aria-label={`사진 ${i + 1}`}><img src={u} alt="" referrerPolicy="no-referrer" loading="lazy" /></button>)}
          </div>
          <div className="lb-c">{open + 1} / {n}</div>
        </div>
      )}
    </>
  );
}
