# Stay-at 데이터 동기화 및 관리자 운영

## 기준 데이터
- 운영 웹: Supabase의 `hotels` 및 연결 통계 테이블을 읽습니다.
- 수집 PC: `pipeline/out`에 원본 백업을 저장하고 `data/hotels`에는 사이트용 사본, `public/hotels`에는 이미지를 저장합니다.
- `AUTO_PUSH=true`이면 성공한 수집 결과의 사이트용 JSON과 이미지가 Git에 자동 커밋·push됩니다. Supabase 업로드 자체는 `--dry-run`이 아닐 때 수행됩니다.
- 운영 환경에서 Supabase 조회가 실패하거나 0건이어도 로컬 JSON으로 대체하지 않습니다.

## 최초 1회 설정
1. Supabase SQL Editor에서 `supabase/migrations/0009_admin_and_sync.sql`을 실행합니다.
2. Supabase Auth에서 관리자 로그인 계정을 생성하거나 초대합니다.
3. Vercel Production 환경변수에 다음을 설정합니다.
   - `NEXT_PUBLIC_SUPABASE_URL`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - `SUPABASE_URL`
   - `SUPABASE_SECRET_KEY` (서버 전용 Secret key)
   - `ADMIN_EMAILS` (Auth 계정 이메일, 여러 개면 쉼표 구분)
   - `REVALIDATE_SECRET`
4. 로컬 `pipeline/.env`에 기존 Supabase/LLM 설정과 함께 아래를 설정합니다.
   - `AUTO_PUSH=true`
   - `AUTO_GIT_REMOTE=origin`
   - `AUTO_GIT_BRANCH=main`
   - `SITE_URL=https://naedonstay.vercel.app`
   - `REVALIDATE_SECRET` (Vercel과 같은 값)

## 기존 호텔 전체 초기화
PR을 main에 반영하고 로컬 PC에서 main을 최신화한 뒤 실행합니다.

```powershell
cd "C:\Users\User\Documents\_Projects\261018_hotel_latest\261130\pipeline"
uv run python reset_data.py
```

`RESET ALL HOTELS` 확인 문구를 입력해야 진행됩니다. Supabase 호텔 및 하위 통계, 로컬 호텔 JSON/이미지, 기존 수집 결과와 작업 대기열을 백업한 뒤 비웁니다. 백업은 `pipeline/out/reset_backups/<timestamp>/`에 남습니다. 방문 이벤트와 관리자 감사 로그, 테이블 구조는 보존합니다.

## 새 호텔 수집 및 자동 동기화
```powershell
cd "C:\Users\User\Documents\_Projects\261018_hotel_latest\261130\pipeline"
uv run python manage.py
```

일반 수집을 실행하면 Supabase에 업로드하고, `AUTO_PUSH=true`이면 JSON/이미지를 Git에 push합니다. Vercel은 main push를 받아 재배포합니다. `--dry-run`은 Supabase 업로드를 하지 않습니다. 공개 여부는 기존 품질 게이트가 판단하므로 업로드 직후 자동으로 공개되지 않을 수 있으며, 관리자 페이지에서 확인 후 공개할 수 있습니다.

## 관리자 페이지
- 주소: `https://naedonstay.vercel.app/admin`
- 검색, 공개/숨김, 호텔 갱신 요청, 방문 페이지 조회와 제휴 클릭, 최근 작업 상태를 제공합니다.
- 운영 숨김은 삭제가 아닌 `published=false`입니다. 완전 삭제는 로컬 `manage.py`의 삭제 메뉴를 사용합니다.
- 갱신 요청을 실제 실행하려면 로컬 worker가 켜져 있어야 합니다.

```powershell
cd "C:\Users\User\Documents\_Projects\261018_hotel_latest\261130\pipeline"
uv run python worker.py
```

worker가 꺼져 있을 때 요청은 Supabase 대기열에 머뭅니다. worker는 로컬 Playwright 및 설정된 로컬 LLM을 사용합니다.

## 주의
- `SUPABASE_SECRET_KEY`는 Vercel 서버와 로컬 worker에만 두고 `NEXT_PUBLIC_*`로 만들지 않습니다.
- 관리자 계정은 Supabase Auth에 등록된 이메일이어야 하며 `ADMIN_EMAILS` 허용 목록에도 포함되어야 합니다.
- 관리자 페이지의 자체 방문 지표는 최근 30일 page view 및 제휴 클릭 이벤트를 집계합니다. 고유 방문자 수가 아니며, 5,000건까지만 조회하는 간단한 1차 통계입니다.


## 수동 레포지토리 push

수집할 때마다 커밋하지 않고 여러 숙소의 로컬 JSON/이미지를 모아 한 번에 배포하려면 `pipeline/.env`에서 `AUTO_PUSH=false`로 설정합니다. 이후 `uv run python manage.py`에서 **레포지토리 push**를 선택하면 다음 내용을 보여줍니다.

- Git에 아직 반영되지 않은 호텔 수 (slug 기준 중복 제거)
- 변경된 호텔 JSON/이미지 파일 수
- 호텔별 이름과 slug
- 현재 브랜치 및 원격 저장소

목록 확인 후 `PUSH`를 입력하면 호텔 JSON/이미지 변경만 하나의 커밋으로 묶어 push합니다. 다른 파일이 이미 Git stage에 있거나 호텔 slug를 판별할 수 없는 파일이 있으면 안전을 위해 중단합니다. `AUTO_GIT_BRANCH`가 설정되어 있으면 해당 브랜치에서만 push됩니다.

`AUTO_PUSH=true` 상태에서도 이 메뉴는 사용할 수 있지만, 정상 자동 push가 완료된 데이터는 변경 사항이 남지 않으므로 보통 대상이 0곳으로 표시됩니다.
