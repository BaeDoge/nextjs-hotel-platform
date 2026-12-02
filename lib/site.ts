// 사이트 주소: Vercel 환경변수 NEXT_PUBLIC_SITE_URL(권장) 또는 Vercel이 주는 프로덕션 도메인을 사용한다.
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ||
  (process.env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}` : "http://localhost:3000")).replace(/\/$/, "");
export const SITE_NAME = "Stay-at";
export const abs = (u: string) => (u.startsWith("http") ? u : `${SITE_URL}${u}`);
