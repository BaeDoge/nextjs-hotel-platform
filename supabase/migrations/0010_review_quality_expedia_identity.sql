-- Stable Expedia identity and review-quality snapshot for hotel upserts.
alter table public.hotels
  add column if not exists review_quality jsonb,
  add column if not exists expedia_id text;

-- Expedia IDs are stable listing identifiers. NULL is allowed for legacy/manual rows.
create unique index if not exists hotels_expedia_id_uidx
  on public.hotels (expedia_id)
  where expedia_id is not null;

notify pgrst, 'reload schema';
