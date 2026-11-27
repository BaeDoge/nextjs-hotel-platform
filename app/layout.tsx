import type { Metadata } from "next";
import { Black_Han_Sans, Noto_Sans_KR } from "next/font/google";
import "./globals.css";
const display = Black_Han_Sans({ weight: "400", preload: false, variable: "--display" });
const sans = Noto_Sans_KR({ weight: ["400", "700"], preload: false, variable: "--sans" });
export const metadata: Metadata = {
  title: "오사카 호텔, 한국인은 몇 점 줬나",
  description: "전체 평점과 한국인 평점을 나란히 비교하고, 가격 흐름까지 보여주는 오사카 호텔 가이드",
};
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko" className={`${display.variable} ${sans.variable}`}>
      <body>
        {children}
        <footer className="foot">이 사이트는 제휴 링크를 통해 예약이 이루어지면 수수료를 받습니다. 표시 가격은 참고가이며 실제 결제 금액은 예약 사이트에서 확인하세요.</footer>
      </body>
    </html>
  );
}
