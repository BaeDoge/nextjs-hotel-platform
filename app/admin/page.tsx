"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { createClient, type Session } from "@supabase/supabase-js";

type HotelRow = { id: string; slug: string; name_ko: string; name_en: string | null; region: string | null; country_code: string | null; published: boolean; affiliate_url: string; created_at: string };
type JobRow = { id: string; job_type: string; target_slug: string; status: string; requested_by: string; created_at: string; message: string | null };
type Dashboard = { hotels: { total: number; published: number }; jobs: { active: number; failed: number }; traffic: { pageViews30d: number; affiliateClicks30d: number; topPages: { pathname: string; views: number }[]; capped: boolean } };

let browserClient: ReturnType<typeof createClient> | null = null;
function getBrowserClient() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) throw new Error("NEXT_PUBLIC_SUPABASE_URL과 NEXT_PUBLIC_SUPABASE_ANON_KEY를 확인하세요.");
  if (!browserClient) browserClient = createClient(url, key, { auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } });
  return browserClient;
}
async function adminFetch<T>(token: string, path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Authorization", "Bearer " + token);
  if (init.body) headers.set("Content-Type", "application/json");
  const response = await fetch(path, { ...init, headers, cache: "no-store" });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.error || "요청을 처리하지 못했습니다.");
  return payload as T;
}
const numberText = (value: number) => value.toLocaleString("ko-KR");
const dateText = (value: string) => new Date(value).toLocaleString("ko-KR", { dateStyle: "short", timeStyle: "short" });

export default function AdminPage() {
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [hotels, setHotels] = useState<HotelRow[]>([]);
  const [jobs, setJobs] = useState<JobRow[]>([]);
  const [search, setSearch] = useState("");
  const [busySlug, setBusySlug] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const client = useMemo(() => { try { return getBrowserClient(); } catch { return null; } }, []);
  useEffect(() => {
    if (!client) { setLoading(false); return; }
    let active = true;
    client.auth.getSession().then(({ data }) => { if (active) { setSession(data.session); setLoading(false); } })
      .catch(() => { if (active) setLoading(false); });
    const { data } = client.auth.onAuthStateChange((_event, nextSession) => setSession(nextSession));
    return () => { active = false; data.subscription.unsubscribe(); };
  }, [client]);

  const reload = useCallback(async (token: string) => {
    try {
      const [summary, hotelData, jobData] = await Promise.all([
        adminFetch<Dashboard>(token, "/api/admin/dashboard"),
        adminFetch<{ hotels: HotelRow[] }>(token, "/api/admin/hotels"),
        adminFetch<{ jobs: JobRow[] }>(token, "/api/admin/jobs"),
      ]);
      setDashboard(summary); setHotels(hotelData.hotels); setJobs(jobData.jobs); setError("");
    } catch (err) { setError(err instanceof Error ? err.message : "관리자 데이터를 불러오지 못했습니다."); }
  }, []);

  useEffect(() => {
    if (!session?.access_token) return;
    let active = true;
    const refresh = async () => { if (active) await reload(session.access_token); };
    void refresh();
    const timer = window.setInterval(refresh, 30000);
    return () => { active = false; window.clearInterval(timer); };
  }, [session?.access_token, reload]);

  async function signIn(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setNotice("");
    if (!client) { setError("Supabase 공개 환경변수가 설정되지 않았습니다."); return; }
    setLoading(true);
    const { data, error: signInError } = await client.auth.signInWithPassword({ email: email.trim(), password });
    setLoading(false);
    if (signInError || !data.session) { setError(signInError?.message || "로그인하지 못했습니다."); return; }
    setSession(data.session); setPassword("");
  }
  async function signOut() {
    if (client) await client.auth.signOut();
    setSession(null); setDashboard(null); setHotels([]); setJobs([]);
  }
  async function togglePublished(hotel: HotelRow) {
    if (!session?.access_token) return;
    setBusySlug(hotel.slug); setError(""); setNotice("");
    try {
      await adminFetch(session.access_token, "/api/admin/hotels", { method: "PATCH", body: JSON.stringify({ slug: hotel.slug, published: !hotel.published }) });
      setNotice((!hotel.published ? "운영 공개" : "운영 숨김") + " 처리했습니다: " + hotel.name_ko);
      await reload(session.access_token);
    } catch (err) { setError(err instanceof Error ? err.message : "공개 상태를 변경하지 못했습니다."); }
    finally { setBusySlug(""); }
  }
  async function refreshHotel(hotel: HotelRow) {
    if (!session?.access_token) return;
    setBusySlug(hotel.slug); setError(""); setNotice("");
    try {
      const result = await adminFetch<{ duplicate?: boolean }>(session.access_token, "/api/admin/hotels/" + encodeURIComponent(hotel.slug) + "/refresh", { method: "POST" });
      setNotice(result.duplicate ? "이미 대기 중인 갱신 작업이 있습니다." : "갱신 작업을 대기열에 등록했습니다. 로컬 worker가 실행하면 수집이 시작됩니다.");
      await reload(session.access_token);
    } catch (err) { setError(err instanceof Error ? err.message : "갱신 작업을 등록하지 못했습니다."); }
    finally { setBusySlug(""); }
  }

  const filteredHotels = hotels.filter((hotel) => [hotel.name_ko, hotel.name_en || "", hotel.region || "", hotel.slug].join(" ").toLowerCase().includes(search.trim().toLowerCase()));
  if (loading) return <main className="wrap admin-shell"><div className="panel">관리자 정보를 확인하고 있습니다.</div></main>;

  if (!session) return (
    <main className="wrap admin-shell"><section className="admin-login panel">
      <span className="eyebrow">STAY-AT ADMIN</span><h1>관리자 로그인</h1>
      <p className="mute">Supabase Auth에 등록하고 ADMIN_EMAILS에 허용한 계정만 접속할 수 있습니다.</p>
      <form onSubmit={signIn} className="admin-form">
        <label>이메일<input type="email" autoComplete="username" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <label>비밀번호<input type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
        <button className="btn primary" type="submit" disabled={loading}>로그인</button>
      </form>
      {error && <p className="admin-error">{error}</p>}
    </section></main>
  );

  return (
    <main className="wrap admin-shell">
      <div className="admin-heading">
        <div><span className="eyebrow">STAY-AT ADMIN</span><h1>운영 관리</h1><p className="mute">{session.user.email}</p></div>
        <div className="admin-actions"><button className="btn ghost" onClick={() => void reload(session.access_token)}>새로고침</button><button className="btn ghost" onClick={() => void signOut()}>로그아웃</button></div>
      </div>
      {error && <p className="admin-error">{error}</p>}{notice && <p className="admin-notice">{notice}</p>}
      <section className="admin-kpis">
        <div className="stat"><b>{numberText(dashboard?.hotels.total ?? 0)}</b><span>등록 호텔</span></div>
        <div className="stat"><b>{numberText(dashboard?.hotels.published ?? 0)}</b><span>운영 공개</span></div>
        <div className="stat"><b>{numberText(dashboard?.traffic.pageViews30d ?? 0)}</b><span>최근 30일 페이지 조회</span></div>
        <div className="stat"><b>{numberText(dashboard?.traffic.affiliateClicks30d ?? 0)}</b><span>최근 30일 제휴 클릭</span></div>
      </section>
      <section className="panel admin-section">
        <div className="admin-section-head"><div><h2>호텔 관리</h2><p className="mute">운영 숨김은 데이터를 삭제하지 않고 published 상태만 변경합니다.</p></div>
          <input className="admin-search" placeholder="호텔명, 지역, slug 검색" value={search} onChange={(event) => setSearch(event.target.value)} /></div>
        <div className="admin-table-wrap"><table className="admin-table">
          <thead><tr><th>호텔</th><th>지역</th><th>상태</th><th>등록일</th><th>작업</th></tr></thead>
          <tbody>{filteredHotels.map((hotel) => <tr key={hotel.id}>
            <td><b>{hotel.name_ko}</b><small>{hotel.name_en || hotel.slug}</small></td>
            <td>{hotel.region || hotel.country_code || "-"}</td>
            <td><span className={hotel.published ? "admin-status on" : "admin-status off"}>{hotel.published ? "공개" : "비공개"}</span></td>
            <td>{dateText(hotel.created_at)}</td>
            <td><div className="admin-row-actions">
              <button className="admin-small" disabled={busySlug === hotel.slug} onClick={() => void refreshHotel(hotel)}>정보 갱신</button>
              <button className="admin-small" disabled={busySlug === hotel.slug} onClick={() => void togglePublished(hotel)}>{hotel.published ? "운영 숨김" : "운영 공개"}</button>
            </div></td>
          </tr>)}
          {!filteredHotels.length && <tr><td colSpan={5} className="admin-empty">등록된 호텔이 없습니다.</td></tr>}</tbody>
        </table></div>
      </section>
      <section className="admin-lower">
        <div className="panel admin-section"><h2>방문 현황</h2><p className="mute">최근 30일 페이지 조회 상위 경로</p>
          {(dashboard?.traffic.topPages || []).map((item) => <div className="admin-top-path" key={item.pathname}><span>{item.pathname}</span><b>{numberText(item.views)}</b></div>)}
          {!dashboard?.traffic.topPages.length && <p className="admin-empty">아직 집계된 조회가 없습니다.</p>}
          {dashboard?.traffic.capped && <p className="mute admin-footnote">최근 30일 이벤트 중 조회 가능한 최대 5,000건 기준입니다.</p>}
        </div>
        <div className="panel admin-section"><h2>수집 작업</h2><p className="mute">대기 또는 실행 중 {dashboard?.jobs.active ?? 0}건 · 실패 {dashboard?.jobs.failed ?? 0}건</p>
          <p className="admin-worker-note">갱신 작업은 로컬 PC의 Python worker가 처리합니다. 로컬에서 <code>uv run python worker.py</code>를 실행해 두세요.</p>
          <div className="admin-jobs">{jobs.map((job) => <div className="admin-job" key={job.id}>
            <div><b>{job.target_slug}</b><small>{dateText(job.created_at)} · {job.requested_by}</small></div>
            <span className={"admin-status " + (job.status === "completed" ? "on" : job.status === "failed" ? "off" : "wait")}>{job.status}</span>
          </div>)}{!jobs.length && <p className="admin-empty">등록된 작업이 없습니다.</p>}</div>
        </div>
      </section>
    </main>
  );
}
