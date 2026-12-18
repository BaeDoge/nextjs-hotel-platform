import { NextRequest, NextResponse } from "next/server";
import { authorizeAdmin } from "@/lib/supabase-admin";
export const dynamic = "force-dynamic";

export async function GET(req: NextRequest) {
  const auth = await authorizeAdmin(req);
  if (!auth.ok) return auth.response;
  const { data, error } = await auth.client.from("hotels")
    .select("id,slug,name_ko,name_en,region,country_code,published,affiliate_url,created_at")
    .order("created_at", { ascending: false }).limit(500);
  if (error) return NextResponse.json({ error: "호텔 목록을 불러오지 못했습니다." }, { status: 500 });
  return NextResponse.json({ hotels: data || [] });
}

export async function PATCH(req: NextRequest) {
  const auth = await authorizeAdmin(req);
  if (!auth.ok) return auth.response;
  let body: { slug?: string; published?: boolean };
  try { body = await req.json(); } catch { return NextResponse.json({ error: "요청 형식이 올바르지 않습니다." }, { status: 400 }); }
  const slug = String(body.slug || "").trim();
  if (!/^[a-z0-9][a-z0-9-]{0,180}$/i.test(slug) || typeof body.published !== "boolean") {
    return NextResponse.json({ error: "숙소 주소와 공개 상태를 확인하세요." }, { status: 400 });
  }
  const { data, error } = await auth.client.from("hotels").update({ published: body.published })
    .eq("slug", slug).select("slug,published").maybeSingle();
  if (error) return NextResponse.json({ error: "숙소 공개 상태를 변경하지 못했습니다." }, { status: 500 });
  if (!data) return NextResponse.json({ error: "해당 숙소를 찾지 못했습니다." }, { status: 404 });
  await auth.client.from("admin_audit_logs").insert({
    actor_email: auth.email, action: body.published ? "publish_hotel" : "hide_hotel",
    target_slug: slug, details: { published: body.published },
  });
  const secret = process.env.REVALIDATE_SECRET;
  if (secret) {
    for (const path of ["/", "/hotels/" + slug, "/sitemap.xml"]) {
      await fetch(new URL("/api/revalidate?path=" + encodeURIComponent(path), req.nextUrl.origin), {
        method: "POST", headers: { "X-Revalidate-Secret": secret }, cache: "no-store",
      }).catch(() => undefined);
    }
  }
  return NextResponse.json({ hotel: data });
}
