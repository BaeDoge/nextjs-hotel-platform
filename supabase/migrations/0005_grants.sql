-- 0005: Data API 권한. 읽기는 anon/authenticated(웹), 쓰기는 service_role(수집기)만.
-- 주의: anon에 INSERT/UPDATE를 주지 마세요. anon 키는 웹에 공개되므로 누구나 데이터를 바꿀 수 있게 됩니다.
grant usage on schema public to anon, authenticated, service_role;
grant select on public.hotels, public.platform_ratings, public.nationality_stats, public.price_snapshots to anon, authenticated;
grant all on public.hotels, public.platform_ratings, public.nationality_stats, public.price_snapshots to service_role;
