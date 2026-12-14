create table hotels (
  id uuid primary key default gen_random_uuid(),
  slug text unique not null,
  name_ko text not null, name_en text, area text, stars int,
  hero_image text, images text[] default '{}',
  facts jsonb, analysis jsonb, lat double precision, lng double precision, nations_source text,
  country_code text, country text, region text, region_slug text,
  affiliate_url text not null,                 -- Expedia Creator 딥링크
  korean_service text default 'unknown' check (korean_service in ('yes','partial','unknown')),
  summary_ko text,
  published boolean default false,             -- 품질 게이트 통과 시에만 true
  created_at timestamptz default now()
);
create table platform_ratings (
  hotel_id uuid references hotels on delete cascade,
  platform text not null,
  rating_all numeric, count_all int,
  rating_kr numeric,  count_kr int,
  url text,
  sample_all numeric, sample_n int, kr_basis text,
  updated_at timestamptz default now(),
  primary key (hotel_id, platform)
);
create table nationality_stats (              -- 집계만 저장 (리뷰 원문/이름 저장 금지)
  hotel_id uuid references hotels on delete cascade,
  country text not null, count int, avg_rating numeric,
  primary key (hotel_id, country)
);
create table price_snapshots (
  hotel_id uuid references hotels on delete cascade,
  captured_at date not null, price_krw int not null, -- 세금·서비스료 포함 1박 총액
  primary key (hotel_id, captured_at)
);
alter table hotels enable row level security;
alter table platform_ratings enable row level security;
alter table nationality_stats enable row level security;
alter table price_snapshots enable row level security;
create policy "read published" on hotels for select using (published);
create policy "read stats for published hotels" on platform_ratings
  for select to anon, authenticated
  using (exists (
    select 1 from public.hotels h
    where h.id = platform_ratings.hotel_id and h.published = true
  ));
create policy "read nations for published hotels" on nationality_stats
  for select to anon, authenticated
  using (exists (
    select 1 from public.hotels h
    where h.id = nationality_stats.hotel_id and h.published = true
  ));
create policy "read prices for published hotels" on price_snapshots
  for select to anon, authenticated
  using (exists (
    select 1 from public.hotels h
    where h.id = price_snapshots.hotel_id and h.published = true
  ));
-- 쓰기는 파이프라인이 service_role 키로만 수행

-- 0005: Data API 권한. 읽기는 anon/authenticated(웹), 쓰기는 service_role(수집기)만.
-- 주의: anon에 INSERT/UPDATE를 주지 마세요. anon 키는 웹에 공개되므로 누구나 데이터를 바꿀 수 있게 됩니다.
grant usage on schema public to anon, authenticated, service_role;
grant select on public.hotels, public.platform_ratings, public.nationality_stats, public.price_snapshots to anon, authenticated;
grant all on public.hotels, public.platform_ratings, public.nationality_stats, public.price_snapshots to service_role;
