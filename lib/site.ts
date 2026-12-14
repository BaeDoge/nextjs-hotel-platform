// NEXT_PUBLIC_SITE_URL을 우선 사용한다. Vercel의 기본값이 placeholder로 설정된 경우 실제 운영 도메인을 사용한다.
const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL || process.env.VERCEL_PROJECT_PRODUCTION_URL;
const isPlaceholderUrl = !!configuredSiteUrl && /your-domain|example\.com/i.test(configuredSiteUrl);
const normalizedSiteUrl = configuredSiteUrl
  ? (configuredSiteUrl.startsWith("http") ? configuredSiteUrl : `https://${configuredSiteUrl}`)
  : "";
export const SITE_URL = (isPlaceholderUrl || !normalizedSiteUrl ? "https://naedonstay.vercel.app" : normalizedSiteUrl).replace(/\/$/, "");
export const SITE_NAME = "Stay-at";
export const abs = (u: string) => (u.startsWith("http") ? u : `${SITE_URL}${u}`);
