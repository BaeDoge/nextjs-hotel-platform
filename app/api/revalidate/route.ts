import { revalidatePath } from "next/cache";
import { NextRequest, NextResponse } from "next/server";
// 파이프라인이 새 호텔을 올린 뒤 호출: POST /api/revalidate?secret=...&path=/hotels/<slug>
export async function POST(req: NextRequest) {
  const secret = process.env.REVALIDATE_SECRET;
  if (!secret || req.nextUrl.searchParams.get("secret") !== secret) return NextResponse.json({ ok: false }, { status: 401 });
  const path = req.nextUrl.searchParams.get("path") ?? "/";
  revalidatePath("/"); revalidatePath(path);
  return NextResponse.json({ ok: true, path });
}
