import { NextRequest, NextResponse } from "next/server";
import { createServiceClient } from "@/lib/supabase-admin";
export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  // Preview 및 로컬 개발 트래픽이 운영 통계에 섞이지 않도록 production 배포만 기록한다.
  if (process.env.VERCEL_ENV !== "production") return NextResponse.json({ ok: true, ignored: true });
  const origin = req.headers.get("origin");
  if (!origin || origin !== req.nextUrl.origin || req.headers.get("sec-fetch-site") === "cross-site") {
    return NextResponse.json({ ok: false }, { status: 403 });
  }
  if (/bot|crawler|spider|preview|facebookexternalhit/i.test(req.headers.get("user-agent") || "")) {
    return NextResponse.json({ ok: true, ignored: true });
  }
  let body: { event?: string; pathname?: string; slug?: string };
  try { body = await req.json(); } catch { return NextResponse.json({ ok: false }, { status: 400 }); }
  const event = body.event;
  const pathname = String(body.pathname || "");
  const slug = body.slug ? String(body.slug) : null;
  if (!["page_view", "affiliate_click"].includes(event || "") || !pathname.startsWith("/") ||
      pathname.startsWith("//") || pathname.includes("?") || pathname.length > 240 ||
      (slug !== null && !/^[a-z0-9][a-z0-9-]{0,180}$/i.test(slug))) {
    return NextResponse.json({ ok: false }, { status: 400 });
  }
  try {
    const { error } = await createServiceClient().from("site_events").insert({ event_type: event, pathname, hotel_slug: slug });
    if (error) throw error;
    return NextResponse.json({ ok: true });
  } catch {
    return NextResponse.json({ ok: false }, { status: 503 });
  }
}
