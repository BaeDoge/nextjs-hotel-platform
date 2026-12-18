import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { NextRequest, NextResponse } from "next/server";

type AdminContext = { ok: true; client: SupabaseClient; email: string } | { ok: false; response: NextResponse };

function assertServiceKey(key: string) {
  if (key.startsWith("sb_secret_")) return;
  try {
    const payload = key.split(".")[1];
    if (!payload) throw new Error("missing token payload");
    const claims = JSON.parse(Buffer.from(payload, "base64url").toString("utf8"));
    if (claims.role !== "service_role") throw new Error("not service_role");
  } catch {
    throw new Error("SUPABASE_SECRET_KEY에는 sb_secret_ 또는 service_role 권한의 키가 필요합니다.");
  }
}

export function createServiceClient(): SupabaseClient {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SECRET_KEY || process.env.SUPABASE_SERVICE_KEY;
  if (!url || !key) throw new Error("서버 전용 Supabase Secret 키 설정을 확인하세요.");
  assertServiceKey(key);
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false } });
}

export async function authorizeAdmin(req: NextRequest): Promise<AdminContext> {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  const secret = process.env.SUPABASE_SECRET_KEY || process.env.SUPABASE_SERVICE_KEY;
  const allowed = new Set((process.env.ADMIN_EMAILS || "").split(",").map((v) => v.trim().toLowerCase()).filter(Boolean));
  if (!url || !anon || !secret || secret.startsWith("sb_publishable_") || allowed.size === 0) {
    return { ok: false, response: NextResponse.json({ error: "관리자 인증 설정이 완료되지 않았습니다." }, { status: 503 }) };
  }
  const token = (req.headers.get("authorization") || "").match(/^Bearer\s+(.+)$/i)?.[1];
  if (!token) return { ok: false, response: NextResponse.json({ error: "로그인이 필요합니다." }, { status: 401 }) };
  try {
    const authClient = createClient(url, anon, { auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false } });
    const { data, error } = await authClient.auth.getUser(token);
    const email = data.user?.email?.trim().toLowerCase();
    if (error || !email) return { ok: false, response: NextResponse.json({ error: "로그인 정보가 만료되었습니다." }, { status: 401 }) };
    if (!allowed.has(email)) return { ok: false, response: NextResponse.json({ error: "관리자 권한이 없는 계정입니다." }, { status: 403 }) };
    return { ok: true, client: createServiceClient(), email };
  } catch {
    return { ok: false, response: NextResponse.json({ error: "관리자 인증 서버에 연결하지 못했습니다." }, { status: 503 }) };
  }
}
