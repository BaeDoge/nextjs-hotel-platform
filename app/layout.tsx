import type { Metadata } from "next";
import Link from "next/link";
import { SITE_NAME, SITE_URL } from "@/lib/site";
import "./globals.css";
import { SiteTracker } from "./ui/SiteTracker";

const TITLE = "Stay-at · 한국인을 위한 숙소 분석기";
const DESC = "Expedia에 등록된 호텔과 리조트의 정보, 여러 예약 사이트의 평점과 한국인 투숙객 후기를 모아 예약 전에 궁금한 정보를 정리합니다.";
const g = process.env.NEXT_PUBLIC_GOOGLE_VERIFICATION, n = process.env.NEXT_PUBLIC_NAVER_VERIFICATION;

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: TITLE, template: `%s · ${SITE_NAME}` },
  description: DESC,
  keywords: ["호텔 추천", "리조트", "한국인 후기", "한국인 리뷰", "호텔 후기 분석", "숙소 비교", "Expedia"],
  alternates: { canonical: "/" },
  robots: { index: true, follow: true },
  openGraph: { title: TITLE, description: DESC, type: "website", locale: "ko_KR", siteName: SITE_NAME, url: "/" },
  twitter: { card: "summary_large_image", title: TITLE, description: DESC },
  verification: { ...(g ? { google: g } : {}), ...(n ? { other: { "naver-site-verification": n } } : {}) },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const site = { "@context": "https://schema.org", "@type": "WebSite", name: SITE_NAME, alternateName: "한국인을 위한 숙소 분석기", url: SITE_URL, inLanguage: "ko-KR" };
  return (
    <html lang="ko">
      <head>
        <link rel="preconnect" href="https://cdn.jsdelivr.net" crossOrigin="" />
        <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />
        <noscript><style>{".reveal{opacity:1!important;transform:none!important}"}</style></noscript>
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(site) }} />
      </head>
      <body>
        <SiteTracker />
        <div className="aurora" aria-hidden="true"><i /><i /><i /></div>
        <header className="nav">
          <div className="nav-in">
            <Link href="/" className="brand"><span className="logo" aria-hidden="true" />Stay-at</Link>
            <nav aria-label="주요 메뉴"><Link href="/#destinations">숙소 찾기</Link><Link href="/#how">분석 방법</Link></nav>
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
