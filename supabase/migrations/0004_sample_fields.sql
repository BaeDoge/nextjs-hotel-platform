
-- 0004: 같은 표본 안의 전체 평균과 한국인 판별 근거
alter table platform_ratings add column if not exists sample_all numeric;
alter table platform_ratings add column if not exists sample_n int;
alter table platform_ratings add column if not exists kr_basis text;
