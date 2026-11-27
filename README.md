# osaka-stay
1. `npm install && npm run dev` (Supabase 없이도 샘플 데이터로 실행됨)
2. Supabase 프로젝트 생성 후 SQL Editor에서 `supabase/schema.sql` 실행, `.env.local`에 URL/anon key 입력
3. Vercel에 import 후 환경변수 등록, 독자 도메인 연결
5. 수집기: `cd pipeline && uv sync && uv run playwright install chromium && cp .env.example .env`
   `uv run python collect.py --expedia-url <Expedia 제휴 링크> --dry-run --debug` (결과는 pipeline/out/*.json)
