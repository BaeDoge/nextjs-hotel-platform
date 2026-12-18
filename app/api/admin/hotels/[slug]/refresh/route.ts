import { NextRequest, NextResponse } from "next/server";
import { authorizeAdmin } from "@/lib/supabase-admin";
export const dynamic = "force-dynamic";

export async function POST(req: NextRequest, context: { params: Promise<{ slug: string }> }) {
  const auth = await authorizeAdmin(req);
  if (!auth.ok) return auth.response;
  const { slug: rawSlug } = await context.params;
  const slug = String(rawSlug || "").trim();
  if (!/^[a-z0-9][a-z0-9-]{0,180}$/i.test(slug)) return NextResponse.json({ error: "숙소 주소가 올바르지 않습니다." }, { status: 400 });
  const hotel = await auth.client.from("hotels").select("slug").eq("slug", slug).maybeSingle();
  if (hotel.error) return NextResponse.json({ error: "숙소 정보를 확인하지 못했습니다." }, { status: 500 });
  if (!hotel.data) return NextResponse.json({ error: "해당 숙소가 없습니다." }, { status: 404 });
  const existing = await auth.client.from("admin_jobs").select("id,status").eq("target_slug", slug)
    .in("status", ["pending", "processing"]).limit(1).maybeSingle();
  if (existing.error) return NextResponse.json({ error: "작업 대기열 조회에 실패했습니다." }, { status: 500 });
  if (existing.data) return NextResponse.json({ queued: true, duplicate: true, job: existing.data });
  const { data, error } = await auth.client.from("admin_jobs").insert({
    job_type: "refresh_hotel", target_slug: slug, status: "pending", requested_by: auth.email,
  }).select("id,status,target_slug,created_at").single();
  if (error) return NextResponse.json({ error: "갱신 작업을 등록하지 못했습니다. SQL 마이그레이션 적용 여부를 확인하세요." }, { status: 500 });
  return NextResponse.json({ queued: true, job: data }, { status: 202 });
}
