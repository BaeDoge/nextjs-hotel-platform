# Stay-at

[English README](README.md) · [서비스 웹사이트](https://naedonstay.vercel.app/)

Stay-at은 한국 여행자가 숙소를 예약하기 전에 확인하고 싶은 정보를 한곳에서 비교할 수 있도록 만든 호텔 분석 플랫폼입니다. 숙소 기본 정보와 여러 여행·리뷰 서비스의 평점, 한국어 후기 분석, 주변 위치 정보를 함께 제공하는 것을 목표로 합니다.

프로젝트는 Next.js 웹사이트와 Python 데이터 수집 파이프라인으로 구성됩니다. 파이프라인은 단일 숙소 수집, 지역별 숙소 발굴, 대기열 일괄 처리, 기존 데이터 갱신을 지원하며, 방향키로 조작하는 터미널 메뉴를 제공합니다.

## 주요 기능

- **숙소 정보 수집:** Expedia 페이지에서 숙소명, 이미지, 좌표, 일부 편의시설 및 체크인 정보를 수집합니다.
- **다중 플랫폼 비교:** 지원하는 예약·리뷰 서비스에서 동일 숙소를 검색하고, 비교 가능한 데이터가 있는 경우 전체 평점과 한국어 후기 평점을 저장합니다.
- **한국어 후기 분석:** 청결, 방음, 수압, 주차, 와이파이, 조식 등 자주 언급되는 항목과 만족·불만족 경향을 분석합니다.
- **리뷰 근거 문구:** 옵션을 활성화하면 일부 항목에 대해 한국어 후기의 짧은 근거 문구를 제한적으로 저장합니다.
- **주변 정보:** OpenStreetMap을 이용해 주변 역, 편의점, 슈퍼마켓 및 주요 장소 정보를 수집합니다.
- **지역별 탐색:** 국가와 지역 기준으로 숙소를 구성하고, 상세 페이지에서 평점 비교, 지도, 이미지 갤러리, FAQ를 제공합니다.
- **수집 운영 기능:** 숙소 발굴, 이어서 실행할 수 있는 배치 수집, 기존 숙소 갱신, 제휴 링크 관리 및 작업 상태 확인을 지원합니다.

## 시스템 구성

~~~text
Expedia 숙소 페이지 / Creator 제휴 링크
                  |
                  v
          Python 수집 파이프라인
          |-- 숙소 기본 정보 및 이미지
          |-- 예약·리뷰 플랫폼 매칭
          |-- 한국어 후기 수집
          |-- 항목별 언급 및 감정 분석
          |-- 편의시설 및 주변 정보
                  |
                  v
          로컬 JSON 및 이미지 파일
                  |
             +----+----+
             |         |
             v         v
        로컬 웹사이트  Supabase
             |         |
             +----+----+
                  |
                  v
           Next.js 웹사이트
                  |
                  v
                Vercel
~~~

## 기술 스택

| 영역 | 기술 |
| --- | --- |
| 웹사이트 | Next.js 15, React 19, TypeScript |
| 데이터 접근 | 로컬 JSON, Supabase |
| 수집 파이프라인 | Python 3.11 이상, uv, Playwright |
| 숙소 매칭 | RapidFuzz |
| 위치 정보 | OpenStreetMap |
| 테스트 | Python unittest, GitHub Actions |
| 배포 | Vercel |

## 데이터 수집 대상

Expedia를 숙소 식별과 기본 정보 수집의 시작점으로 사용합니다. 수집 어댑터는 Booking.com, Trip.com, Agoda, Tripadvisor, Google Maps, 여기어때, 야놀자, Rakuten Travel, 트리플, 호텔패스, 인터파크 등의 서비스를 지원합니다. Klook, 마이리얼트립, 잇큐, Jalan 등 일부 서비스용 어댑터도 포함되어 있습니다.

네이버와 카카오 검색 API 인증정보를 설정하면 한국어 콘텐츠를 추가로 수집할 수 있습니다.

실제 데이터 확보 범위는 숙소와 제공자별로 다릅니다. 신뢰할 수 있는 숙소 매칭과 사용 가능한 데이터를 확보한 경우에만 결과에 반영합니다. 평점이나 후기 수가 비어 있다면 해당 데이터를 확보하지 못했거나 표본 기준을 충족하지 못했다는 의미이며, 낮은 평점을 뜻하지 않습니다.

## 시작하기

### 요구 사항

- Node.js 20 이상 및 npm
- Python 3.11 이상
- [uv](https://docs.astral.sh/uv/)
- Playwright 수집을 위한 Google Chrome 또는 Chromium
- 선택 사항: Supabase 프로젝트
- 선택 사항: 네이버 검색 API 인증정보

### 웹사이트 실행

저장소 루트에서 실행합니다.

~~~bash
npm ci
npm run dev
~~~

Supabase 또는 사용자 지정 사이트 주소를 사용하려면 `.env.example`을 복사해 `.env.local`을 만들고 환경변수를 설정합니다. 개발 서버는 [http://localhost:3000](http://localhost:3000)에서 확인할 수 있습니다.

Supabase가 설정되지 않은 경우 웹사이트는 `data/hotels/`와 `pipeline/out/`의 로컬 JSON 데이터를 읽을 수 있습니다.

### 수집 파이프라인 설정

저장소 루트에서 실행합니다.

~~~bash
cd pipeline
uv sync
uv run playwright install chromium
~~~

`.env.example`을 `.env`로 복사한 뒤 사용하려는 데이터 소스에 필요한 인증정보를 설정합니다.

통합 터미널 메뉴를 실행합니다.

~~~bash
uv run python manage.py
~~~

메뉴는 **위·아래 방향키와 Enter**로 조작하며, Q를 누르면 이전 메뉴 또는 종료 화면으로 이동합니다. 단일 숙소 수집, 지역별 발굴, 발굴 후 일괄 수집, 배치 수집, 기존 숙소 갱신, 제휴 링크 관리, Creator Toolbox 이미지 수집, 네이버 API 확인, 배치 상태 조회 및 테스트 기능을 제공합니다.

기존 개별 Python 스크립트와 명령행 파라미터도 그대로 사용할 수 있습니다.

## 파이프라인 명령어

아래 명령은 `pipeline/` 디렉터리에서 실행합니다.

숙소 한 곳을 수집하고 로컬 JSON으로 저장합니다. `--dry-run`은 Supabase 업로드를 건너뜁니다.

~~~bash
uv run python collect.py --expedia-url "<Expedia 숙소 페이지 또는 Creator 링크>" --dry-run --evidence
~~~

목적지의 Expedia 검색 결과에서 숙소 대기열을 생성합니다.

~~~bash
uv run python discover.py --region-id <지역_ID> --destination "<도시, 지역, 국가>" --out queue/city.csv --max 300
~~~

대기열에 있는 숙소를 순서대로 수집합니다.

~~~bash
uv run python batch.py --queue queue/city.csv --max-hotels 10 --dry-run
~~~

기존 숙소 정보를 갱신합니다.

~~~bash
uv run python refresh.py --older-than 14 --max-hotels 20 --dry-run
~~~

기존 사이트 데이터의 제휴 링크 목록을 만들고 반영합니다.

~~~bash
uv run python links.py todo
uv run python links.py apply
~~~

네이버 검색 API 인증정보를 확인하고 테스트를 실행합니다.

~~~bash
uv run python check_naver.py
uv run python -m unittest discover -s tests -v
~~~

배치 실행기는 재실행 가능한 진행 상태와 단계별 결과를 `pipeline/out/batch_state.json`에 저장합니다. `pipeline/out/`에는 수집 결과, 디버그 캡처 및 임시 실행 파일이 저장되며 Git 추적 대상에서 제외됩니다.

### 로컬 수집 및 Supabase 게시

기본 수집 결과는 `pipeline/out/`의 원본 JSON과 `data/hotels/`의 웹사이트용 JSON으로 저장됩니다. `--dry-run`은 Supabase 쓰기 작업만 건너뛰며 로컬 파일은 생성합니다. 로컬 JSON과 이미지를 배포 사이트에 반영하려면 대상 파일을 커밋하고 연결된 배포 브랜치에 push해야 합니다.

Supabase 업로드를 사용하려면 수집기 환경변수를 설정하고 `--dry-run` 없이 실행합니다. 기본 실행은 게시 품질 기준을 적용합니다. `--publish`는 해당 기준을 명시적으로 우회하므로 검토된 업데이트나 통제된 테스트에만 사용해야 합니다.

## Expedia Creator 제휴 링크

Expedia Travel Creator Program은 현재 공개 API를 제공하지 않는다고 안내하고 있습니다. 추적 가능한 링크는 로그인한 계정의 Creator Toolbox 또는 Link Builder에서 생성해야 하며, 임의의 추적 파라미터를 조합해 만들어서는 안 됩니다.

- [Expedia Creator Program: API 제공 여부](https://help.creator.expediagroup.com/hc/en-us/articles/33222360022295-Do-you-offer-API-access)
- [제휴 링크 생성 방법](https://help.creator.expediagroup.com/hc/en-us/articles/13164069784727-How-do-I-create-Affiliate-Links)

숙소 발굴 스크립트는 일반 Expedia 페이지 URL을 대기열에 추가하고 `affiliate_url`은 비워 둡니다. 제휴 성과 추적이 필요한 경우 예약 링크로 사용할 Creator 추적 링크를 해당 대기열 행에 입력해야 합니다. `links.py`는 기존 사이트 숙소 데이터와 일치하는 대기열 항목의 링크를 정리하고 반영하는 기능을 제공합니다.

## 환경변수

### 수집기: `pipeline/.env`

| 변수 | 용도 |
| --- | --- |
| `SUPABASE_URL` | Supabase 프로젝트 URL |
| `SUPABASE_SERVICE_KEY` | 수집기 전용 서버 측 service-role 또는 secret 키 |
| `SITE_URL` | 페이지 재검증에 사용할 배포 사이트 주소 |
| `REVALIDATE_SECRET` | 재검증 엔드포인트의 공유 비밀값 |
| `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` | 선택적 네이버 검색 API 인증정보 |
| `NAVER_API` | 네이버 API 모드: `hub` 또는 `legacy` |
| `KAKAO_REST_API_KEY` | 선택적 카카오 검색 API 키 |
| `LLM_URL`, `LLM_MODEL` | 한국어 호텔명 변환을 위한 선택적 OpenAI 호환 엔드포인트 |

### 웹사이트: 저장소 루트의 `.env.local`

| 변수 | 용도 |
| --- | --- |
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase 프로젝트 URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | 브라우저에서 사용하는 공개 읽기용 키 |
| `NEXT_PUBLIC_SITE_URL` | canonical URL 기준 주소 |
| `REVALIDATE_SECRET` | 페이지 재검증 엔드포인트의 공유 비밀값 |
| `NEXT_PUBLIC_GOOGLE_VERIFICATION` | 선택적 Google Search Console 인증값 |
| `NEXT_PUBLIC_NAVER_VERIFICATION` | 선택적 네이버 서치어드바이저 인증값 |

`SUPABASE_SERVICE_KEY`를 `NEXT_PUBLIC_` 변수로 노출하거나 실제 인증정보를 저장소에 커밋하지 마세요.

새 Supabase 프로젝트에는 `supabase/schema.sql`을 사용할 수 있습니다. 기존 데이터베이스는 프로젝트의 마이그레이션 이력에 따라 `supabase/migrations/`의 SQL을 적용합니다.

## 데이터 처리 원칙 및 한계

- 후기 원문 전체를 웹사이트 숙소 데이터에 리뷰 코퍼스로 저장하지 않습니다.
- 집계 평점, 표본 수, 항목별 언급 수, 만족도 비율을 저장합니다. `--evidence`를 사용하면 일부 항목의 짧은 한국어 후기 근거 문구도 제한적으로 저장합니다.
- 한국인 후기 판별은 각 데이터 소스가 제공하는 국적·언어 정보에 따라 달라집니다. 가능한 경우 판별 기준을 함께 기록합니다.
- 후기 감정 분석은 키워드와 패턴에 기반하므로 개별 리뷰의 확정적인 판정이 아닌 전반적인 경향을 나타냅니다.
- 플랫폼별 평점 척도와 후기 표본, 수집 가능 여부는 서로 다릅니다. 플랫폼 간 수치는 참고용 비교 지표이며 완전히 동일한 측정값은 아닙니다.
- CAPTCHA나 접근 제어를 우회하지 않습니다. 외부 자료와 이미지의 재배포 전에는 각 제공자의 이용 조건을 확인해야 합니다.

## 저장소 구조

~~~text
app/                    Next.js 페이지 및 UI
lib/                    숙소 데이터, 지역 그룹 및 후기 분석
data/hotels/             웹사이트용 숙소 JSON
public/hotels/           웹사이트 숙소 이미지
supabase/                DB 스키마 및 마이그레이션
pipeline/
  manage.py              방향키 기반 통합 터미널 메뉴
  collect.py             단일 숙소 수집
  discover.py            목적지 검색 및 대기열 생성
  batch.py               대기열 일괄 수집
  refresh.py             기존 숙소 갱신
  links.py               제휴 링크 목록 및 반영
  tools/                 Creator Toolbox 보조 도구
  queue/                 CSV 수집 대기열
  tests/                 파이프라인 회귀 테스트
  out/                   실행 결과 및 진단 파일 (Git 제외)
.github/workflows/       파이프라인 자동 테스트
~~~
