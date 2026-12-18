import { NextRequest, NextResponse } from "next/server";
import { authorizeAdmin } from "@/lib/supabase-admin";
export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const auth = await authorizeAdmin(req);
  if (!auth.ok) return auth.response;
  const { data, error } = await auth.client.from("admin_jobs")
    .select("id,job_type,target_slug,status,requested_by,created_at,started_at,finished_at,message")
    .order("created_at", { ascending: false }).limit(20);
  if (error) return NextResponse.json({ error: "작업 이력을 불러오지 못했습니다." }, { status: 500 });
  return NextResponse.json({ jobs: data || [] });
}
