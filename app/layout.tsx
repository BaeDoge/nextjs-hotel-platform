import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Stay-at · 한국인을 위한 숙소 분석기", template: "%s · Stay-at" },
  description: "여러 예약 사이트의 평점과 후기를 모아, 한국인 투숙객은 어떻게 평가했는지 한눈에 보여주는 숙소 분석기",
  openGraph: { title: "Stay-at · 한국인을 위한 숙소 분석기", description: "한국인 기준으로 다시 읽는 숙소 평점과 후기", type: "website", locale: "ko_KR" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <head>
        <link rel="preconnect" href="https://cdn.jsdelivr.net" crossOrigin="" />
        <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />
        <noscript><style>{".reveal{opacity:1!important;transform:none!important}"}</style></noscript>
      </head>
      <body>
        <div className="aurora" aria-hidden="true"><i /><i /><i /></div>
        <header className="nav">
          <div className="nav-in">
            <Link href="/" className="brand"><span className="logo" aria-hidden="true" />Stay-at</Link>
            <nav aria-label="주요 메뉴"><Link href="/#explore">숙소 분석</Link><Link href="/#how">분석 방법</Link></nav>
          </div>
        </header>
        {children}
        <footer className="foot">
          <p><b>Stay-at</b> · 한국인을 위한 숙소 분석기</p>
          <p>이 사이트는 제휴 링크를 통해 예약이 이루어지면 수수료를 받습니다. 표시 가격과 평점은 참고용이며, 실제 결제 금액과 최신 후기는 예약 사이트에서 확인하세요.</p>
        </footer>
      </body>
    </html>
  );
}
