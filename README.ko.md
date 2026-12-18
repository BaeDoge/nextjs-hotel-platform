# Stay-at

[English README](README.md) · [서비스 웹사이트](https://naedonstay.vercel.app/)

Stay-at은 한국 여행자가 숙소를 예약하기 전에 여러 예약·리뷰 서비스의 평점, 전체 언어 후기 분석, 한국어 후기 분석, 주변 정보를 함께 확인할 수 있도록 만든 호텔 분석 플랫폼입니다.

웹사이트는 Next.js로, 수집 파이프라인은 Python과 Playwright로 구성됩니다. 데이터 수집의 시작점은 Expedia이며, **사이트에 등록하는 모든 숙소에는 Expedia Creator 추적 링크가 필수**입니다.

![Stay-at 숙소 탐색 화면](docs/images/stay-at-home.png)

## 수집 메뉴

저장소의 pipeline 디렉터리에서 실행합니다.

~~~bash
uv run python manage.py
~~~

메뉴는 위·아래 방향키와 Enter로 조작합니다.

| 메뉴 | 하는 일 |
| --- | --- |
| 호텔 한 곳 수집 | Expedia 숙소 주소 또는 이미 발급된 Creator 제휴 링크 하나를 입력해 수집합니다. 일반 Expedia 주소라면 제휴 링크 생성을 먼저 시도합니다. |
| 지역 숙소 자동 수집 | Osaka처럼 도시명을 입력해 추천 숙소 후보를 찾습니다. 기본 실행은 검토용 테스트로, Supabase 업로드·사이트 JSON 생성·이미지 다운로드·Git push를 하지 않습니다. 후보를 확인한 뒤 실제 수집 및 반영 모드를 명시적으로 선택해야 합니다. |
| 기존 숙소 정보 갱신 | 제휴 링크가 저장된 숙소 중 오래된 데이터를 다시 수집합니다. |
| 최근 수집 결과 | 최근 수집 상태와 성공·실패 건수를 확인합니다. |
| 등록 숙소 삭제 | 로컬 JSON과 Supabase에 등록된 숙소를 조회하고 선택한 숙소를 삭제합니다. |
| 테스트 실행 | 파이프라인 회귀 테스트를 실행합니다. |
| 레포지토리 push | 변경된 숙소 파일을 slug별로 묶어 확인한 뒤 `PUSH`를 입력하면 숙소 JSON과 이미지 파일만 commit/push합니다. 다른 파일이 이미 stage되어 있으면 중단합니다. |

대기열 CSV와 브라우저 실행은 내부에서 자동 처리하므로 별도로 파일 경로나 브라우저를 지정할 필요가 없습니다.

등록 숙소 삭제에서는 지역 또는 숙소명으로 검색한 뒤 번호를 선택합니다. 삭제 전 로컬 JSON, 수집 원본 JSON, 숙소 이미지 폴더는 `pipeline/out/deleted_hotels/`에 백업합니다. Supabase에 등록된 숙소는 `hotels` 행을 삭제하며, 외래 키의 `ON DELETE CASCADE`에 따라 플랫폼 평점, 국적 통계, 가격 기록도 함께 삭제합니다. 삭제 대상 이름을 확인한 다음 `DELETE`를 입력해야 실제 삭제가 진행됩니다. Supabase 인증정보가 없을 때는 로컬 파일만 삭제하며, 별도로 `LOCAL ONLY` 확인을 요구합니다.

## 최초 1회 Expedia Creator Toolbox 연결

자동화 브라우저는 pipeline/.browser-profile에 로그인 정보를 보존합니다. 처음 실행할 때 브라우저가 열리면 Expedia Group Travel Creator Program 계정으로 로그인하고 다음을 한 번 설정해 주세요.

1. Creator 대시보드의 **Tool Settings**에서 Creator Toolbox를 On으로 설정합니다.
2. **Creator Toolbox** 탭에서 Expedia 사이트를 선택합니다.
3. **Open Creator Toolbox**를 눌러 Expedia 페이지를 엽니다.
4. 터미널로 돌아와 Enter를 누릅니다.

설정 후 파이프라인은 숙소 페이지에서 **Get Link**를 눌러 클립보드에 생성된 추적 링크를 확인합니다. 로그인 유지나 Toolbox 상태가 풀린 경우에는 같은 설정을 다시 해야 할 수 있습니다.

Creator Toolbox를 켜기 전에 Expedia 숙소 페이지가 이미 열려 있었다면 해당 페이지를 새로고침해야 툴바가 나타날 수 있습니다. 파이프라인은 최초 설정 후 이 새로고침을 자동 수행합니다. 툴바가 계속 나타나지 않으면 `pipeline/out/debug/creator_toolbox/`의 탭별 스크린샷과 HTML을 확인하세요.

Expedia 공식 안내:
- [웹에서 Creator Toolbox 활성화](https://help.creator.expediagroup.com/hc/en-us/articles/18048768072855-How-do-I-activate-the-Creator-Toolbox-on-the-web)
- [Get Link로 제휴 링크 복사](https://help.creator.expediagroup.com/hc/en-us/articles/18048954202391-How-to-create-and-copy-an-affiliate-link)

**추적 링크를 확인하지 못한 숙소는 수집 및 사이트 등록을 진행하지 않습니다.** 일반 Expedia URL을 임의로 제휴 링크처럼 저장하지 않습니다. Creator Toolbox가 표시되지 않거나 접근 제한이 발생하면 자동으로 우회하지 않고 해당 숙소를 건너뜁니다.

## 수집 데이터

- Expedia 숙소명, 대표 이미지, 좌표, 편의시설 및 체크인 정보
- Booking.com, Trip.com, Agoda, Tripadvisor, Google Maps, 여기어때, 야놀자, Rakuten Travel 등 지원 플랫폼의 평점과 후기
- 한국어 후기의 만족도·항목별 분석과 전체 언어 후기의 별도 만족도·주제 분석\n- 영어는 기존 분석 규칙을 사용하고, 일본어·중국어 등 기타 언어는 선택적으로 로컬 OmniRoute LLM으로 한국어 번역 후 동일한 항목 체계로 분석\n- 플랫폼별 수집 텍스트 표본 수, 한국어 표본 수, 플랫폼에 표시된 전체 리뷰 수
- OpenStreetMap 기반 주변 역, 상점 및 편의시설

숙소 이미지는 기본 호텔 수집 과정에서 자동 다운로드합니다. 별도의 Creator Toolbox 이미지 수집 작업은 필요하지 않습니다.

한국어 후기 검색은 카카오 검색 연동이 설정된 경우 사용합니다. 네이버 검색 API 연동은 파이프라인에서 제거했습니다. 단, 웹사이트 소유권 확인에 사용하는 NEXT_PUBLIC_NAVER_VERIFICATION 설정은 검색 API와 별개이므로 유지합니다.

## 설치 및 실행

요구 사항: Node.js 20 이상, Python 3.11 이상, uv, Playwright Chromium 또는 Google Chrome.

~~~bash
cd pipeline
uv sync
uv run playwright install chromium
cp .env.example .env
uv run python manage.py
~~~

Windows PowerShell에서는 환경 파일 복사 명령으로 Copy-Item .env.example .env를 사용하면 됩니다.

웹사이트 실행은 저장소 루트에서 합니다.

~~~bash
npm ci
npm run dev
~~~

## 개별 명령

pipeline 디렉터리에서 실행합니다.

~~~bash
uv run python collect.py --expedia-url "<Expedia 숙소 URL 또는 Creator 추적 링크>"
uv run python -m unittest discover -s tests -v
~~~

discover.py와 batch.py는 지역 자동 수집 메뉴에서 연속 실행하는 내부 작업이므로 일반적인 사용에서는 직접 실행하거나 CSV를 편집할 필요가 없습니다.

## 환경변수

설정 파일은 `pipeline/.env`입니다.

후기 번역·분류는 공유 llama-server에 직접 연결하는 구성을 권장합니다. `pipeline/.env`에
`REVIEW_LLM_BASE_URL=http://127.0.0.1:8080/v1`을 추가하면 됩니다. 이 설정은 블로그 생성 프로젝트가 사용하는 OmniRoute(`20128`) 설정을 변경하지 않습니다. `REVIEW_LLM_BASE_URL`을 설정하지 않으면 기존 OmniRoute 설정으로 동작합니다.

| 변수 | 용도 |
| --- | --- |
| `SUPABASE_URL` | Supabase 프로젝트 URL |
| `SUPABASE_SECRET_KEY` | 수집·삭제용 서버 전용 `sb_secret_...` 키 |
| `SUPABASE_SSL_VERIFY` | Supabase HTTPS 인증서 검증 여부. 코드 기본값은 `true`이며, 이 저장소의 사내망용 `.env.example`은 `false`로 설정합니다. 일반 네트워크에서는 `true`를 사용하세요. |
| `SUPABASE_CA_BUNDLE` | 선택: 인증서 검증을 유지하면서 추가할 사내 CA 인증서(PEM) 파일 경로 |
| `SUPABASE_SERVICE_KEY` | 기존 환경변수 이름도 하위 호환으로 지원합니다. `SUPABASE_SECRET_KEY`가 우선합니다. |
| `REVIEW_LLM_BASE_URL` | 선택: 후기 번역·분류용 직접 LLM 주소. 설정하면 OmniRoute보다 우선하며 공유 llama-server는 `http://127.0.0.1:8080/v1` 권장 |
| `REVIEW_LLM_API_KEY` | 직접 llama-server에 `--api-key`를 설정한 경우만 입력. OmniRoute 키를 이 주소로 전달하지 않습니다. |
| `OMNIROUTE_BASE_URL` | `REVIEW_LLM_BASE_URL`이 없을 때 사용하는 호환용 OmniRoute API 주소 (예: `http://127.0.0.1:20128/v1`) |
| `OMNIROUTE_API_KEY` | OmniRoute API 키. 직접 llama-server 연결 시에는 사용하지 않습니다. |
| `OMNIROUTE_MODEL` | 기본 `Qwen3.6-35B-A3B-UD-Q4_K_M.gguf` |
| `OMNIROUTE_TIMEOUT` | LLM 번역 묶음별 요청 제한 시간(초), 기본 120. 전체 작업 시간이 아니라 요청 하나의 제한 시간입니다. |
| `OMNIROUTE_BATCH_SIZE` | 한 묶음에 보낼 최대 후기 수, 기본 4(최대 12). |
| `OMNIROUTE_REVIEW_MAX_CHARS` | 후기 1건당 번역 입력 최대 길이(문자), 기본 1200. |
| `OMNIROUTE_BATCH_MAX_CHARS` | 한 묶음의 후기 입력 총 길이 상한(문자), 기본 2400. |
| `OMNIROUTE_MAX_TOKENS` | 번역 응답 토큰 상한, 기본 3200. 실제 묶음 길이에 따라 더 낮게 적용됩니다. |
| `OMNIROUTE_TRANSLATE_EN` | 영어 리뷰도 로컬 LLM 번역·분석, 기본 `true` (`false`이면 기존 규칙 사용) |
| `DISCOVER_MAX_HOTELS` | 지역 자동 수집 최대 숙소 수, 기본 20 |
| `AUTO_PUSH` | 숙소 데이터의 제한된 Git push를 활성화합니다. 기존 `AUTO_GIT_DEPLOY` 설정도 하위 호환으로 지원합니다. |
| `AUTO_GIT_DEPLOY` | `AUTO_PUSH` 이전 설정 이름으로 하위 호환 지원 |
| `AUTO_GIT_BRANCH` | 자동 push를 허용할 브랜치, 기본 `main` |
| `ADMIN_EMAILS` | Supabase Auth로 로그인할 수 있는 관리자 이메일 allowlist |
| `AUTO_GIT_REMOTE` | Git remote 이름, 기본 `origin` |
| `AUTO_GIT_BRANCH` | 자동 배포를 허용할 브랜치, 기본 `main` |
| `SITE_URL` | 페이지 재검증에 사용할 배포 사이트 주소 |
| `REVALIDATE_SECRET` | 재검증 엔드포인트 공유 비밀값 |
| `SITE_SSL_VERIFY` | Vercel 캐시 갱신 HTTPS 인증서 검증 여부. 코드 기본값은 `true`, 사내망용 `.env.example`은 `false`입니다. 일반 네트워크에서는 `true`를 사용하세요. |
| `KAKAO_REST_API_KEY` | 선택적 카카오 검색 API 키 |
| `KAKAO_TIMEOUT` | 카카오 블로그/카페 검색 요청 제한 시간(초), 기본 10 |
| `KAKAO_MAX_PAGES` | 블로그/카페 검색 페이지 수, 각각 기본 2페이지(최대 4) |
| `LLM_URL`, `LLM_MODEL` | 한국어 호텔명 변환을 위한 선택적 OpenAI 호환 엔드포인트 |

카카오 검색은 기본적으로 블로그와 카페를 각각 최대 2페이지(요청 최대 4회), 요청당 10초 제한으로 실행합니다. 사내망 응답이 느리다면 `KAKAO_TIMEOUT`을 조정할 수 있습니다. 외국어 후기 번역은 기본 4건씩 보내되, 후기별 최대 1200자와 묶음당 총 2400자로 입력 크기를 제한합니다. 번역 묶음마다 요청 시작·완료·실패 로그를 출력하며, timeout이 계속되면 `OMNIROUTE_BATCH_SIZE=2`와 `OMNIROUTE_BATCH_MAX_CHARS=1200`으로 더 작게 시험할 수 있습니다. `OMNIROUTE_TIMEOUT`은 각 묶음 요청 하나의 제한 시간입니다.

실제 인증정보는 저장소에 커밋하지 마세요. `SUPABASE_SECRET_KEY`는 `NEXT_PUBLIC_` 변수로 노출해서는 안 됩니다. Secret 키는 서버 측 수집·삭제 작업에만 사용하고, 웹사이트 공개 조회에는 Publishable 키를 사용합니다. Supabase HTTPS 인증서는 기본적으로 운영체제의 신뢰 저장소로 검증합니다. 사내 HTTPS 검사 CA가 별도로 필요하면 IT 담당자가 제공한 PEM 인증서 경로를 `SUPABASE_CA_BUNDLE`에 지정할 수 있습니다. 사내망에서 인증서 검증 자체가 불가능한 경우에는 `SUPABASE_SSL_VERIFY=false`로 끌 수 있습니다. 이 저장소의 `.env.example`은 해당 사내망 실행 환경에 맞춰 `false`로 설정되어 있으며, 일반 네트워크에서는 `true`로 변경하세요. 이 설정은 Supabase 연결(숙소 삭제 및 신규 데이터 업로드)에만 적용되며, 서버 인증서의 신원을 확인하지 않으므로 신뢰할 수 있는 사내 네트워크에서만 사용해야 합니다. 코드에서 환경변수가 없을 때의 기본값은 `true`입니다. Vercel 캐시 갱신은 별도의 `SITE_SSL_VERIFY` 설정을 사용하며, 숙소 삭제와 신규 숙소 수집 후의 캐시 갱신 요청 모두에 적용됩니다. 사내망에서 인증서 오류가 발생하면 `pipeline/.env`에 `SITE_SSL_VERIFY=false`를 지정할 수 있습니다. 이때에도 HTTPS 암호화는 유지되지만 서버 인증서의 신원 확인은 생략됩니다. 삭제 결과에서 캐시 갱신 실패는 숙소 파일 삭제 결과와 분리해서 표시합니다.

### 후기 번역 및 분류 LLM

`REVIEW_LLM_BASE_URL`을 설정하면 후기 번역·분류 요청은 OmniRoute보다 직접 llama-server 등 OpenAI 호환 엔드포인트에 우선 연결합니다. 이 주소에는 `OMNIROUTE_API_KEY`를 전달하지 않으며, 서버에서 별도 API 키를 요구할 때만 `REVIEW_LLM_API_KEY`를 사용합니다. 설정하지 않으면 기존 OmniRoute 설정을 사용합니다. 번역 응답은 JSON Schema 형식으로 요청하며, 파싱이 불가능한 응답이 연속으로 발생하면 남은 배치를 중단합니다.

### Supabase 컬럼 오류(PGRST204)

업로드 시 `PGRST204`와 함께 `review_quality` 또는 `expedia_id` 컬럼을 찾을 수 없다는 오류가 발생하면, 기존 0006~0008 마이그레이션과 별도로 **0010 마이그레이션이 아직 적용되지 않은 것**입니다. 최신 SQL부터 역순으로 실행했더라도 해당 파일이 실행되지 않았다면 같은 오류가 발생합니다.

Supabase Dashboard > SQL Editor에서 저장소의 `supabase/migrations/0010_review_quality_expedia_identity.sql` 전체를 실행하세요.

~~~sql
alter table public.hotels
  add column if not exists review_quality jsonb,
  add column if not exists expedia_id text;

create unique index if not exists hotels_expedia_id_uidx
  on public.hotels (expedia_id)
  where expedia_id is not null;

notify pgrst, 'reload schema';
~~~

이 마이그레이션은 이미 존재하는 호텔 행을 삭제하거나 재생성하지 않습니다. `IF NOT EXISTS`로 컬럼을 추가하고, 기존 행의 `expedia_id`가 NULL인 상태는 그대로 둡니다. 새로 수집하는 숙소부터 Expedia ID가 저장되며, 같은 Expedia ID가 다른 slug로 다시 유입되는 것을 DB UNIQUE 인덱스가 차단합니다.

그 외 `facts`, `analysis`, 지역 컬럼 오류는 각각 `0006_facts.sql`, `0007_analysis_geo.sql`, `0008_regions.sql`을 적용해야 합니다. 컬럼은 이미 있는데 캐시만 오래된 경우에는 `NOTIFY pgrst, 'reload schema';`를 실행하세요. 실행 후 재수집하면 됩니다.

## 리뷰 등록 품질 게이트

숙소는 아래 조건을 모두 충족해야 등록 대상이 됩니다.

- 매칭된 플랫폼 중 리뷰 수가 20건 이상인 플랫폼이 3개 이상
- 리뷰 본문을 20건 이상 확보한 플랫폼이 3개 이상
- 적격 플랫폼 대비 수집 성공률 50% 이상
- 수집한 리뷰 본문 총 100건 이상

기준에 미달한 결과는 `pipeline/out/quarantine/`에 격리합니다. 격리된 숙소는 `data/hotels/`, Supabase 및 사이트 배포용 데이터에 반영하지 않으며, 같은 slug로 등록된 기존 정상 데이터는 유지합니다. 유효한 Expedia Creator 추적 링크도 등록의 필수 조건입니다.

## 중복 숙소 수집 방지

- Expedia 검색 결과와 배치 CSV는 Expedia ID로 한 실행 안의 중복을 제거합니다.
- 배치 이력은 Expedia ID를 키로 보관하며, 최근 정상 Supabase 업로드가 완료된 동일 URL은 설정된 재수집 기간 동안 건너뜁니다.
- 단일 Expedia 링크 수집도 로컬 원본 JSON, 사이트 JSON, Supabase의 Expedia ID를 대조하고 기존 canonical slug를 재사용합니다.
- Supabase `hotels.expedia_id`에는 UNIQUE 인덱스를 적용합니다. 기존 행은 ID가 NULL로 남으며, 재수집 시 slug 또는 숙소명·좌표 검증을 거쳐 새 ID를 연결합니다.
- 서로 다른 Expedia ID라도 숙소명이 매우 유사하고 좌표가 300m 이내이면 자동 등록하지 않고 수동 확인 대상으로 중단합니다. 이는 오탐 가능성이 있는 후보를 자동 병합하지 않기 위한 보수적 차단입니다.
- 이 안전장치는 Expedia ID가 동일한 중복을 강하게 방지합니다. 숙소명이 크게 다르거나 좌표가 없는 서로 다른 Expedia listing까지 동일 물리 숙소라고 100% 판별하는 것은 보장하지 않습니다.

## Supabase 데이터 기준 및 게시

운영 사이트는 Supabase를 호텔 데이터의 단일 기준으로 사용합니다. Supabase 조회가 실패하면 오류를 표시하며, 조회 성공 결과가 0건이어도 로컬 JSON으로 조용히 대체하지 않습니다. 로컬 개발 환경에서 Supabase 환경변수가 없을 때에만 기존 JSON fallback을 사용합니다.

수집 결과는 리뷰 품질 게이트와 제휴 링크 검증을 모두 통과해야 저장됩니다. 로컬 `data/hotels/` JSON과 `public/hotels/` 이미지는 개발 및 데이터 변경 관리에 사용하지만, Supabase가 설정된 운영 환경의 대체 데이터로 사용하지 않습니다.

`AUTO_PUSH=true`이면 숙소 JSON과 이미지 경로만 제한적으로 Git에 반영합니다. 기존 `AUTO_GIT_DEPLOY` 설정 이름도 하위 호환으로 지원합니다. `manage.py`의 **레포지토리 push** 메뉴는 변경된 숙소 파일을 slug별로 묶어 보여주고, 사용자가 `PUSH`를 입력한 경우에만 해당 숙소 JSON과 이미지 파일을 commit/push합니다. 무관한 파일이 stage되어 있으면 작업을 중단합니다.

## 관리자 페이지와 로컬 worker

`/admin`은 Supabase Auth와 `ADMIN_EMAILS` allowlist를 이용해 관리자를 인증합니다. 숙소 검색, 공개/숨김 변경, 정보 갱신 요청, 최근 페이지 조회·제휴 클릭 이벤트 수, 작업 대기열 및 최근 작업 상태를 확인할 수 있습니다. 페이지·클릭 지표는 이벤트 집계이며 고유 방문자 수가 아닙니다.

관리자 갱신 요청은 Supabase `admin_jobs`에 저장됩니다. `pipeline/`에서 `uv run python worker.py`를 실행하면 로컬 worker가 Playwright 브라우저와 설정된 로컬 LLM을 이용해 작업을 처리합니다. 운영 웹 서버가 직접 브라우저 수집을 수행하는 구조는 아닙니다.

`uv run python reset_data.py`는 숙소 데이터를 초기화하는 파괴적 관리 작업입니다. 실행 전에 기존 데이터를 백업하므로, 명령을 실행하기 전 스크립트와 백업 위치를 확인해야 합니다.

## 저장소 구조

~~~text
app/                    Next.js 페이지 및 UI
lib/                    숙소 데이터, 지역 그룹 및 후기 분석
data/hotels/             제휴 링크가 확인된 웹사이트용 숙소 JSON
public/hotels/           웹사이트 숙소 이미지
supabase/                DB 스키마 및 마이그레이션
pipeline/
  manage.py              단순화된 터미널 메뉴
  affiliate.py           Creator 링크 생성 및 검증
  collect.py             단일 숙소 수집
  discover.py            지역 검색 및 추적 링크 자동 생성
  batch.py               내부 일괄 수집 처리
  refresh.py             기존 숙소 갱신
  worker.py              Supabase 관리자 작업 대기열 처리
  reset_data.py          백업 후 숙소 데이터 초기화
  delete_hotels.py       등록 숙소 삭제 및 로컬 백업
  images.py              숙소 대표 이미지 자동 다운로드
  tests/                 파이프라인 회귀 테스트
  out/                   내부 대기열, 실행 결과 및 진단 파일 (Git 제외)
.github/workflows/       자동 테스트
~~~

## 데이터 처리 원칙

- 후기 원문 전체를 웹사이트에 리뷰 코퍼스로 저장하지 않습니다.
- 상세 분석에는 개인정보 패턴을 제거한 짧은 발췌 일부만 표시합니다. 이메일, 연락처, URL, 예약 식별번호 등은 저장 전에 가리며, 전체 리뷰를 노출하지 않습니다.
- 집계 평점, 실제 수집한 리뷰 텍스트 표본 수, 플랫폼 전체 표시 리뷰 수, 항목별 언급 수 및 만족도 비율을 저장합니다.
- 전체 언어 만족도와 한국어 리뷰 만족도는 별도 지표로 유지하며, 서로 다른 모집단을 섞어 한국어 만족도로 표시하지 않습니다.
- 외국어 원문은 호텔 JSON에 저장하지 않습니다. 로컬 LLM 번역은 분석 중 메모리에서만 사용하고, 사이트에는 집계 및 짧은 근거 발췌만 저장합니다.
- 리뷰 감정은 로컬 LLM이 후기 전체 문맥과 주제별 언급을 함께 고려해 분류합니다. 전체 감정과 항목별 감정을 `positive`, `negative`, `mixed`, `neutral`로 구분하며, 수집된 표본의 경향을 나타내는 지표이지 전체 투숙객의 확정적 의견은 아닙니다. 기존 규칙 기반 결과는 자동 재분류되지 않으므로 새 분류 결과를 반영하려면 숙소를 다시 수집하거나 갱신해야 합니다.
- CAPTCHA나 접근 제어를 우회하지 않습니다. 외부 자료와 이미지의 재배포 전에는 각 제공자의 이용 조건을 확인해야 합니다.
