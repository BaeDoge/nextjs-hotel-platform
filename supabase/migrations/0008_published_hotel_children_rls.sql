-- Restrict public reads of child records to hotels that are published.
-- service_role retains its write privileges and bypasses row-level security.
drop policy if exists "read stats" on public.platform_ratings;
drop policy if exists "read nations" on public.nationality_stats;
drop policy if exists "read prices" on public.price_snapshots;

drop policy if exists "read stats for published hotels" on public.platform_ratings;
drop policy if exists "read nations for published hotels" on public.nationality_stats;
drop policy if exists "read prices for published hotels" on public.price_snapshots;

create policy "read stats for published hotels" on public.platform_ratings
  for select to anon, authenticated
  using (exists (
    select 1 from public.hotels h
    where h.id = platform_ratings.hotel_id and h.published = true
  ));

create policy "read nations for published hotels" on public.nationality_stats
  for select to anon, authenticated
  using (exists (
    select 1 from public.hotels h
    where h.id = nationality_stats.hotel_id and h.published = true
  ));

create policy "read prices for published hotels" on public.price_snapshots
  for select to anon, authenticated
  using (exists (
    select 1 from public.hotels h
    where h.id = price_snapshots.hotel_id and h.published = true
  ));
