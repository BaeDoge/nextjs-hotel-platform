# Stay-at

[English README](README.md)

Stay-at은 한국 여행자가 숙소를 예약하기 전에 궁금해하는 정보를 한곳에서 비교할 수 있도록 만든 숙소 큐레이션 플랫폼입니다. 여러 예약·리뷰 플랫폼의 평점과 한국어 후기 분석, 주변 위치 정보를 모아 숙소별 특징을 살펴볼 수 있습니다.

프로젝트는 Next.js 웹사이트와 Python 데이터 수집 파이프라인으로 구성됩니다.

## 주요 기능

- Expedia에서 숙소 정보, 이미지, 좌표를 수집합니다.
- 지원하는 예약·리뷰 플랫폼에서 동일 숙소를 검색합니다.
- 비교 가능한 표본이 있는 경우 전체 평점과 한국인 후기 평점을 함께 제공합니다.
- 한국어 후기를 분석해 만족도, 자주 언급되는 장점과 확인할 점을 정리합니다.
- 편의시설과 역, 편의점, 슈퍼마켓 등 주변 정보를 추출합니다.
- 숙소 목록, 상세 페이지, 이미지 갤러리, 지도, 평점 비교, FAQ를 제공합니다.
- 로컬 JSON 기반 개발과 Supabase 기반 게시를 지원합니다.
- canonical 메타데이터, Open Graph, 구조화 데이터, 사이트맵을 생성합니다.

## 시스템 구성

~~~text
Expedia 숙소 URL
       |
       v
Python 수집 파이프라인
  |-- 숙소 정보, 이미지, 좌표
  |-- 예약·리뷰 플랫폼 매칭
  |-- 한국어 후기 수집 및 분석
  |-- 편의시설 및 주변 정보 추출
       |
       v
웹사이트용 숙소 JSON
       |
       +-------------------+
       |                   |
       v                   v
    로컬 JSON            Supabase
       |                   |
       +---------+---------+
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
| 데이터 저장 | 로컬 JSON, Supabase |
| 수집 파이프라인 | Python 3.11 이상, uv, Playwright |
| 매칭 | RapidFuzz |
| 위치 정보 | OpenStreetMap |
| 배포 | Vercel |

## 데이터 수집 대상

Expedia를 숙소 식별과 기본 정보 수집의 시작점으로 사용하고, Booking.com, Trip.com, Agoda, Tripadvisor, Google Maps, 여기어때, 야놀자, 네이버 블로그·카페 등 지원하는 예약·리뷰 서비스에서 동일 숙소를 검색합니다.

Rakuten Travel, Jalan, Ikyu, Klook, 트리플, 호텔패스 등 일부 서비스용 어댑터도 제공됩니다. 실제 수집 가능 여부는 각 서비스의 페이지 구조와 숙소 매칭 정확도에 따라 달라집니다. 신뢰할 수 있는 숙소 매칭과 사용 가능한 데이터를 확보한 경우에만 결과에 반영합니다.

## 요구 사항

- Node.js 및 npm
- Python 3.11 이상
- uv
- Playwright 수집을 위한 Google Chrome 또는 Chromium
- 선택 사항: Supabase 프로젝트
- 선택 사항: 한국어 후기 수집을 위한 네이버 검색 API 인증정보

## 로컬 실행

### 1. 숙소 한 곳 수집

저장소 루트에서 실행합니다.

~~~powershell
cd pipeline
uv sync
uv run playwright install chromium
Copy-Item .env.example .env
uv run python collect.py --expedia-url "<Expedia 숙소 링크 또는 Creator 제휴 링크>" --dry-run --evidence
~~~

수집 결과는 pipeline/out에 저장되고, 기본 설정에서는 웹사이트가 읽을 수 있는 JSON 파일도 저장소 루트의 data/hotels에 생성됩니다. --dry-run 옵션은 Supabase 업로드를 건너뜁니다.

네이버 검색 API를 사용하려면 pipeline/.env에 다음 값을 추가합니다.

~~~dotenv
NAVER_CLIENT_ID=발급받은_ID
NAVER_CLIENT_SECRET=발급받은_SECRET
~~~

### 2. 웹사이트 실행

저장소 루트로 돌아와 실행합니다.

~~~powershell
cd ..
npm ci
Copy-Item .env.example .env.local
npm run dev
~~~

브라우저에서 http://localhost:3000 을 엽니다.

Supabase가 설정되지 않은 경우 사이트는 data/hotels와 pipeline/out의 로컬 JSON을 읽습니다. 수집 결과를 게시하기 전에 확인할 때 유용합니다.

## Supabase 연동 및 게시

1. Supabase 프로젝트를 생성합니다.
2. 새 DB라면 Supabase SQL Editor에서 supabase/schema.sql을 실행합니다. 기존 DB라면 supabase/migrations/의 마이그레이션을 순서대로 적용하고 0008_published_hotel_children_rls.sql까지 실행합니다.
3. 수집기 환경변수를 pipeline/.env에 설정합니다.
4. 웹사이트 환경변수를 저장소 루트의 .env.local에 설정합니다.
5. --dry-run을 제외하고 수집기를 실행하면 데이터를 업로드합니다. --publish는 일반 품질 기준을 의도적으로 건너뛰는 테스트 또는 통제된 업데이트에만 사용합니다.

수집기 환경변수:

| 변수 | 용도 |
| --- | --- |
| SUPABASE_URL | Supabase 프로젝트 URL |
| SUPABASE_SERVICE_KEY | 수집기에서 사용하는 서버 전용 service-role/secret 키 |
| SITE_URL | 즉시 페이지 갱신 요청에 사용할 배포 사이트 주소 |
| REVALIDATE_SECRET | X-Revalidate-Secret 요청 헤더로 전달하는 페이지 재검증 공유 비밀값 |
| NAVER_CLIENT_ID, NAVER_CLIENT_SECRET | 선택적 네이버 검색 API 인증정보 |
| LLM_URL, LLM_MODEL | 한국어 호텔명 변환용 선택적 OpenAI 호환 엔드포인트 |

웹사이트 환경변수:

| 변수 | 용도 |
| --- | --- |
| NEXT_PUBLIC_SUPABASE_URL | Supabase 프로젝트 URL |
| NEXT_PUBLIC_SUPABASE_ANON_KEY | 브라우저에서 사용하는 공개 읽기용 키 |
| NEXT_PUBLIC_SITE_URL | canonical URL에 사용할 사이트 주소 |
| REVALIDATE_SECRET | 페이지 재검증 엔드포인트의 공유 비밀값 |
| NEXT_PUBLIC_GOOGLE_VERIFICATION | 선택적 Google Search Console 인증값 |
| NEXT_PUBLIC_NAVER_VERIFICATION | 선택적 네이버 서치어드바이저 인증값 |

SUPABASE_SERVICE_KEY를 NEXT_PUBLIC_ 변수로 노출하거나 실제 인증정보를 저장소에 커밋하지 마세요. 공개 클라이언트는 게시된 숙소 정보와 평점 집계를 읽고, 데이터 수집 및 쓰기 작업은 서버 전용 키를 사용합니다.

## 여러 숙소 수집

Expedia 검색 결과에서 숙소 대기열 CSV를 만듭니다.

~~~powershell
cd pipeline
uv run python discover.py --out queue/osaka.csv --max 300
~~~

먼저 소량을 로컬에서 수집합니다.

~~~powershell
uv run python batch.py --queue queue/osaka.csv --max-hotels 10 --dry-run
~~~

결과를 확인한 뒤 --max-hotels를 늘리고, 업로드할 준비가 되면 --dry-run을 제외합니다. 배치 실행기는 pipeline/out/batch_state.json에 진행 상태를 저장하며, --force를 지정하지 않으면 최근 수집한 숙소는 건너뜁니다.

다른 도시를 수집하려면 Expedia의 지역 ID와 목적지 정보를 지정합니다.

~~~powershell
uv run python discover.py --region-id <지역_ID> --destination "<도시, 지역, 국가>" --out queue/city.csv --max 300
~~~

## 제휴 링크

숙소 수집에는 Expedia Creator에서 생성한 제휴 링크를 사용하는 것이 좋습니다. 수집기는 전달된 제휴 URL을 숙소 예약 링크로 저장합니다.

relink.py를 이용하면 Creator 링크의 추적 파라미터를 기존 Expedia 숙소 URL에 적용할 수 있습니다. 먼저 --dry-run으로 변경 대상을 확인하고, Creator 대시보드에서 실제 클릭이 정상적으로 집계되는지 검증한 뒤 사용하세요.

## 데이터 처리 원칙

- 후기 원문 전체는 저장하지 않습니다. `--evidence` 옵션을 사용하면 한국인 투숙객이 한국어로 작성한 짧은 근거 문구를 항목별 긍정·부정 각각 최대 3개까지 저장합니다.
- 저장되는 후기 정보는 집계된 평점, 표본 수, 감정 비율, 키워드 및 항목별 언급 횟수입니다. `--evidence`를 지정한 경우에만 한국인 투숙객의 한국어 리뷰에서 추출한 짧은 근거 문구도 함께 저장됩니다.
- 숙소 정보, 플랫폼별 평점, 이미지 URL, 일부 편의시설 정보와 주변 장소 집계는 웹사이트 데이터에 저장됩니다.
- 숙소별 후기 표본과 플랫폼 수집 범위는 다를 수 있습니다. 점수가 비어 있다면 필요한 데이터나 표본 기준이 충족되지 않았다는 의미입니다.

## 검색 노출 및 배포

숙소 상세 페이지별 canonical 메타데이터, Open Graph, Hotel 및 BreadcrumbList 구조화 데이터, robots.txt, sitemap.xml을 제공합니다.

Vercel에 배포하려면 웹사이트 환경변수를 Vercel 프로젝트에 등록하고 저장소를 연결합니다. 로컬 JSON 방식으로 숙소를 게시할 경우 data/hotels의 대상 JSON과 public/hotels의 이미지 파일을 커밋하고 연결된 브랜치에 push합니다.

## 저장소 구조

~~~text
app/                    Next.js 페이지 및 UI
lib/                    숙소 데이터 로딩 및 후기 분석
public/hotels/          웹사이트 숙소 이미지
data/hotels/            웹사이트용 숙소 JSON
supabase/               스키마 및 DB 마이그레이션
pipeline/               Python 수집·매칭·분석 도구
~~~

## 운영 시 참고사항

- 외부 플랫폼의 페이지 구조와 접근 정책은 변경될 수 있습니다. 수집 실패 시 해당 플랫폼의 실행 로그를 확인하세요.
- CAPTCHA나 접근 제어를 우회하지 않습니다. 수동 확인이 필요한 경우 브라우저에서 직접 처리합니다.
- 플랫폼마다 평점 척도가 다릅니다. 서로 다른 사이트의 점수는 동일한 기준으로 간주하지 않고 참고 지표로 제공합니다.
- 한국어 후기 감정 분석은 키워드 기반 추정치이며 원문 후기를 읽는 과정을 대체하지 않습니다.
- 수집한 데이터와 이미지의 재배포 전에 각 제공자의 이용 조건과 이미지 사용 조건을 확인하세요.

## 라이선스

적용되는 라이선스가 있다면 저장소의 LICENSE 파일을 확인하세요.
