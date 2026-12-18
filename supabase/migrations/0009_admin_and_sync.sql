-- Admin UI, local refresh queue, and privacy-minimal first-party site events.
create table if not exists public.admin_jobs (
  id uuid primary key default gen_random_uuid(),
  job_type text not null check (job_type in ('refresh_hotel')),
  target_slug text not null,
  status text not null default 'pending' check (status in ('pending', 'processing', 'completed', 'failed')),
  requested_by text not null,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz,
  message text
);
create index if not exists admin_jobs_status_created_idx on public.admin_jobs(status, created_at);

create table if not exists public.site_events (
  id bigserial primary key,
  event_type text not null check (event_type in ('page_view', 'affiliate_click')),
  pathname text not null,
  hotel_slug text,
  created_at timestamptz not null default now()
);
create index if not exists site_events_created_type_idx on public.site_events(created_at desc, event_type);

create table if not exists public.admin_audit_logs (
  id bigserial primary key,
  actor_email text not null,
  action text not null,
  target_slug text,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists admin_audit_logs_created_idx on public.admin_audit_logs(created_at desc);

alter table public.admin_jobs enable row level security;
alter table public.site_events enable row level security;
alter table public.admin_audit_logs enable row level security;
revoke all on public.admin_jobs, public.site_events, public.admin_audit_logs from anon, authenticated;
grant all on public.admin_jobs, public.site_events, public.admin_audit_logs to service_role;
grant usage, select on sequence public.site_events_id_seq, public.admin_audit_logs_id_seq to service_role;
