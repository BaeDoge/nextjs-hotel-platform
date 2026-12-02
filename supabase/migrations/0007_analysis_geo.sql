alter table hotels add column if not exists analysis jsonb;
alter table hotels add column if not exists lat double precision;
alter table hotels add column if not exists lng double precision;
alter table hotels add column if not exists nations_source text;
