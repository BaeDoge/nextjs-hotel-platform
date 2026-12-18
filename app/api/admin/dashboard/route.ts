import { NextRequest, NextResponse } from "next/server";
import { authorizeAdmin } from "@/lib/supabase-admin";
export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const auth = await authorizeAdmin(req);
  if (!auth.ok) return auth.response;
  const since = new Date(Date.now() - 30 * 86400_000).toISOString();
  const [total, published, active, failed, eventResult] = await Promise.all([
    auth.client.from("hotels").select("id", { count: "exact", head: true }),
    auth.client.from("hotels").select("id", { count: "exact", head: true }).eq("published", true),
    auth.client.from("admin_jobs").select("id", { count: "exact", head: true }).in("status", ["pending", "processing"]),
    auth.client.from("admin_jobs").select("id", { count: "exact", head: true }).eq("status", "failed"),
    auth.client.from("site_events").select("event_type,pathname").gte("created_at", since).order("created_at", { ascending: false }).limit(5000),
  ]);
  const firstError = [total, published, active, failed, eventResult].find((r) => r.error);
  if (firstError?.error) return NextResponse.json({ error: "관리자 DB 조회에 실패했습니다. SQL 마이그레이션 적용 여부를 확인하세요." }, { status: 500 });
  const events = eventResult.data || [];
  const paths = new Map<string, number>();
  for (const event of events) if (event.event_type === "page_view") paths.set(event.pathname, (paths.get(event.pathname) || 0) + 1);
  return NextResponse.json({
    hotels: { total: total.count || 0, published: published.count || 0 },
    jobs: { active: active.count || 0, failed: failed.count || 0 },
    traffic: {
      pageViews30d: events.filter((x) => x.event_type === "page_view").length,
      affiliateClicks30d: events.filter((x) => x.event_type === "affiliate_click").length,
      topPages: [...paths.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8).map(([pathname, views]) => ({ pathname, views })),
      capped: events.length >= 5000,
    },
  });
}
