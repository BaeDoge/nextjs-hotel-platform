# Stay-at

**한국 여행자가 숙소를 고를 때 실제로 궁금한 것만 모아 보여주는 숙소 큐레이션 플랫폼입니다.**
같은 숙소의 평점을 여러 예약 사이트에서 모아 한 화면에 비교하고, "한국인은 어떻게 평가했는지"를 따로 보여줍니다.
오사카에서 시작해 도시를 하나씩 넓혀갑니다. 예약은 제휴 링크(Expedia 등)로 연결됩니다.

---

## 1. 5분 만에 내 화면에서 보기 (Supabase 없이)

준비물: Node.js, [uv](https://docs.astral.sh/uv/), Chrome. Windows PowerShell 기준입니다.

**① 숙소 하나 수집하기**
```powershell
cd pipeline
uv sync
uv run playwright install chromium
uv run python collect.py --expedia-url <Expedia 제휴 링크> --dry-run
```
- `<Expedia 제휴 링크>`는 Expedia Creator에서 만든 숙소 링크입니다. (예: `https://expedia.com/affiliates/osaka-hotels-....pV0A6gZ`)
- 브라우저 창이 열렸다가 닫히고, 몇 분 뒤 플랫폼별 결과가 로그로 나옵니다.
- 결과는 `pipeline/out/<숙소>.json`에 저장됩니다.

**② 웹에서 확인하기** (저장소 맨 위 폴더에서)
```powershell
cd ..
npm install
npm run dev
```
브라우저에서 http://localhost:3000 을 열면 수집한 숙소가 목록에 나오고, 숙소를 누르면 **플랫폼별 평점 보드**가 보입니다.
다른 숙소를 더 보고 싶으면 ①을 링크만 바꿔 반복하세요.

> 화면에 "(샘플)" 숙소만 보인다면 `pipeline/out/`에 JSON이 없다는 뜻입니다. ①을 먼저 실행하세요.

## 2. 내 사이트에 올리기 (Supabase + Vercel)

1. [Supabase](https://supabase.com)에서 프로젝트를 만들고 SQL Editor에서 `supabase/schema.sql`을 실행합니다.
2. `pipeline/.env`를 만듭니다. (`.env.example`을 복사해서 채우기)
   ```
   SUPABASE_URL=...            # Project Settings > API > Project URL
   SUPABASE_SERVICE_KEY=...    # service_role(또는 Secret) 키. anon/publishable 키가 아님! 절대 공개 금지
   SITE_URL=https://내도메인    # 배포 후 입력
   REVALIDATE_SECRET=임의의긴문자열
   ```
3. 웹 쪽 `.env.local`을 만듭니다.
   ```
   NEXT_PUBLIC_SUPABASE_URL=...
   NEXT_PUBLIC_SUPABASE_ANON_KEY=...    # anon 키
   REVALIDATE_SECRET=위와 같은 값
   ```
4. Vercel에 저장소를 연결하고 같은 환경변수를 등록합니다. 독자 도메인도 연결하세요.
5. 업로드합니다. (`--dry-run`을 **빼야** 올라갑니다)
   ```powershell
   cd pipeline
   uv run python collect.py --expedia-url <Expedia 제휴 링크> --publish
   ```
   `--publish`는 후기 수 기준을 무시하고 바로 게시합니다(테스트용). 빼면 기준을 통과한 숙소만 게시됩니다.

### Vercel에 실제 숙소 올리기 (DB 없이)
수집기가 사이트용 데이터와 사진까지 만들어 줍니다.
```powershell
cd pipeline
uv run python collect.py --expedia-url <Expedia 제휴 링크>    # data/hotels/<숙소>.json + public/hotels/<숙소>/*.jpg 생성
cd ..
git add data public
git commit -m "숙소 추가"
git push                                                       # Vercel이 자동으로 다시 배포
```
- `pipeline/img_crawler.py`로 받던 방식을 쓰지 않아도 됩니다. 수집기가 이미 읽은 Expedia 이미지 주소를 바로 내려받습니다. (`--no-images`를 주면 원격 주소를 그대로 씁니다)
- 사이트에는 Expedia 페이지에서 읽은 "한국인 체크리스트"(조식·욕조·세탁·금연·한국어 응대 등)와 가까운 역 정보가 함께 표시됩니다. 페이지 구조가 달라 못 읽으면 해당 카드는 숨겨지고, `--debug`로 `out/debug/expedia_text.txt`를 확인해 `pipeline/facts.py`를 고치면 됩니다.

### 제휴 링크 확인 (중요)
`discover.py`로 모은 숙소는 일반 Expedia 주소라서, 그대로 올리면 **예약돼도 수익이 잡히지 않습니다.** (수집 로그에 "제휴 링크가 아닙니다"가 나오고, Vercel 빌드 로그에도 경고가 남습니다.)
제휴 추적값(`clickref` 등)은 **클릭마다 달라서 한 링크의 값을 다른 숙소에 복사해 쓸 수 없습니다.** 숙소마다 Creator 도구에서 링크를 만들어야 합니다.
```powershell
cd pipeline
uv run python links.py todo      # 제휴 링크가 필요한 숙소를 links_todo.csv로 저장
#  → links_todo.csv의 expedia_url마다 Creator 도구에서 링크를 만들어 affiliate_url 칸에 붙여넣기
uv run python links.py apply     # data/hotels/*.json 과 queue/*.csv 에 반영
```
새 숙소는 처음부터 Creator 링크로 `collect.py --expedia-url <Creator 링크>`를 실행하면 됩니다.

### 네이버 검색 키 받기 (NAVER API HUB)
네이버 개발자센터(developers.naver.com)의 검색 API는 **신규 키 발급이 중단**됐고, 새 키는 **NAVER API HUB(네이버 클라우드 플랫폼)** 에서 받습니다. 개발자센터에서 만든 키로 `check_naver.py`를 돌리면 401(`Scope Status Invalid`)이 나는 이유입니다.
1. 네이버 클라우드 플랫폼(https://www.ncloud.com)에 가입/로그인하고 콘솔에서 **NAVER API HUB**로 이동합니다. 사용 안내: https://api.ncloud-docs.com/docs/naver-api-hub-overview
2. API HUB에서 **검색** API(블로그 검색 등)를 이용 신청하고, **API 키(Key ID / Key)** 를 발급받습니다. 요금·무료 범위는 콘솔에서 확인하세요.
3. `pipeline/.env`에 넣습니다. (이름은 그대로 `NAVER_CLIENT_ID`/`NAVER_CLIENT_SECRET`을 씁니다)
   ```
   NAVER_API=hub
   NAVER_CLIENT_ID=API HUB의 Key ID
   NAVER_CLIENT_SECRET=API HUB의 Key
   ```
4. 확인: `uv run python check_naver.py` (성공하면 검색 결과 건수가 나옵니다)
- 예전 개발자센터 키를 이미 갖고 있다면 `NAVER_API=legacy`로 두면 그대로 쓸 수 있습니다.
- 네이버가 어렵다면 보조로 다음(카카오) 검색을 쓸 수 있습니다: `.env`에 `KAKAO_REST_API_KEY`(카카오 개발자 사이트의 REST API 키)를 넣으세요. 정책은 카카오 문서에서 확인하세요.
- 네이버/다음 키가 없어도 구글 지도 한국어 리뷰, 여기어때·야놀자 후기, Trip.com 후기만으로 분석이 만들어집니다. 키는 한국어 후기를 더 늘려주는 보조 수단입니다.

### 후기 분석을 더 크게: 옵션
- `--deep`: 플랫폼별 800건, 네이버 600건까지 모읍니다(오래 걸림).
- `--evidence`: 항목별로 후기 속 짧은 근거 문구도 함께 저장하고 상세 페이지에 보여줍니다. 기본은 집계만 저장합니다. (외부 후기 문구를 보여주는 것이므로 약관을 확인하세요)
- 후기는 한국어와 영어를 분석합니다. 방음·수압/온수·주차·엘리베이터·벌레·청결·체크인·짐 보관·와이파이·냉난방 같은 숙박 핵심 항목을 따로 세고, 항목별 "단점 사전 고지"와 한국인/해외 투숙객 차이를 보여줍니다.

### 여러 나라·지역 (오사카 → 강릉·제주)
- `collect.py`가 Expedia 숙소 좌표로 **나라와 지역을 자동 판별**합니다(예: 일본 / 오사카). 틀리면 `--country-code kr --region 강릉 --region-slug gangneung`처럼 직접 지정하세요.
- 사이트: 메인에서 나라 → 지역 → 숙소 순서로 들어갑니다. `lib/regions.ts`의 `COMING_SOON`에 적으면 "곧 만나요"로 표시됩니다. 예전에 올린 숙소는 일본/오사카로 자동 처리됩니다.
- 국내(강릉·제주)는 Expedia 숙소가 적고 여기어때·야놀자 국내 주소 형식이 달라, 수집 어댑터를 따로 맞춰야 할 수 있습니다.

### 갱신
```powershell
cd pipeline
uv run python refresh.py --older-than 14 --max-hotels 20     # 14일 넘은 숙소부터 다시 수집
```
상세 페이지에는 "데이터 기준 날짜"가 작게 표시됩니다.

### 봇 차단 대응
- 캡차를 자동으로 풀거나 브라우저 지문을 위장하는 방식은 쓰지 않습니다. 약관 문제와 유지 비용이 크고, 막히면 대신 아래 방법으로 줄입니다.
- **직접 연 Chrome에 붙기**: `pipeline/utils/chrome.bat`으로 연 Chrome에 `--cdp http://localhost:9222`(chrome.bat의 포트에 맞추세요)로 붙으면 실제 사용자 프로필이라 의심을 덜 받습니다.
- **직접 해결하기**: `--pause-on-block`을 주면 차단 화면에서 멈추고, 브라우저에서 직접 확인한 뒤 Enter를 누르면 이어갑니다.
- **자동 제외**: 같은 플랫폼이 연속 3번 실패하면 7일간 건너뜁니다(`out/platform_health.json`).
- 기본 실행에서 뺀 곳: Klook, Ikyu, Jalan, 마이리얼트립(평점을 못 읽거나 검색 실패). 필요하면 `--platforms klook,ikyu`처럼 직접 지정하세요.

### 검색 노출(SEO) 설정
사이트는 숙소마다 제목·설명·canonical·Open Graph·구조화 데이터(Hotel, BreadcrumbList)와 `sitemap.xml`, `robots.txt`를 자동으로 만듭니다.
1. Vercel 환경변수 `NEXT_PUBLIC_SITE_URL`에 실제 도메인을 넣습니다. (예: `https://stay-at.kr`) 독자 도메인을 연결하세요.
2. **Google Search Console**에서 사이트를 등록하고, HTML 태그 인증의 `content` 값을 `NEXT_PUBLIC_GOOGLE_VERIFICATION`에 넣습니다.
3. **네이버 서치어드바이저**에서 사이트를 등록하고, HTML 태그 인증의 `content` 값을 `NEXT_PUBLIC_NAVER_VERIFICATION`에 넣습니다.
4. 두 곳 모두 `https://내도메인/sitemap.xml`을 제출합니다. 숙소를 추가해 배포하면 사이트맵이 자동으로 갱신됩니다.
5. 숙소 페이지 제목은 "<호텔명> 후기 · 한국인 평점 분석" 형태라 "호텔명 + 후기" 검색에 맞춰져 있습니다.

## 3. 명령어 옵션

| 옵션 | 의미 |
|---|---|
| `--dry-run` | 수집만 하고 `pipeline/out/`에 저장. Supabase에는 올리지 않음 |
| `--publish` | 품질 기준을 무시하고 바로 게시 (테스트용). 올리려면 `--dry-run`을 함께 쓰지 마세요 |
| `--debug` | 실패한 플랫폼의 HTML/스크린샷을 `pipeline/out/debug/`에 저장 |
| `--platforms yeogi,booking` | 일부 플랫폼만 수집 |
| `--limit 300` | Booking/Agoda 리뷰 표본 수 |
| `--headless` | 브라우저 창 없이 실행 (Expedia가 차단할 수 있음) |
| `--no-images` | 사진을 내려받지 않고 Expedia 원격 주소를 사용 |
| `--no-site-data` | `data/hotels/` 사이트용 JSON을 만들지 않음 |
| `--platforms kr` | 한국 플랫폼만 수집 (프리셋: `default`, `all`, `kr`) |
| `--cdp http://localhost:9222` | `pipeline/utils/chrome.bat`으로 연 Chrome에 붙어서 수집 (봇 의심 감소) |
| `--pause-on-block` | 봇 차단 화면이 보이면 멈추고, 직접 해결한 뒤 Enter로 이어감 |
| `--ignore-health` | 연속 실패로 자동 제외된 플랫폼도 실행 |
| `--no-nearby` | 주변 역/편의시설(OpenStreetMap) 조회를 건너뜀 |
| `--ko-limit 300` | 네이버 후기 최대 수 |
| `--city`, `--area` | 도시 영문명(구글 지도 검색용) / 사이트에 표시할 지역명 |

## 4. 연동 플랫폼 종류

| 종류 | 플랫폼 | 가져오는 값 | 상태 |
|---|---|---|---|
| 글로벌 종합 예약(OTA) | Expedia | 공식 평점, 이미지, 호텔명·좌표 | 동작 |
| | Booking.com | 리뷰어 국적별 점수 | 동작 (한국인 후기가 적어 표본 20건 이상일 때만 한국인 평점 계산) |
| | Trip.com | 전체 평점 | 동작 |
| | Agoda | 전체 평점, 리뷰어 국적 표본 | 평점 동작 / 국적 수집은 실험적 |
| 리뷰·지도 | Tripadvisor | 전체 평점 | 동작 |
| | Google 지도 | 전체 평점 | 동작 |
| 한국 예약 플랫폼 (투숙객 대부분 한국인) | 여기어때 | 한국인 평점 | 동작 |
| | 야놀자(NOL) | 한국인 평점 | 동작 |
| | 마이리얼트립 | 한국인 평점 | 검색 실패 (URL 확인 필요) |
| 일본 현지 예약 | Rakuten Travel | 전체 평점 | 실험적 |
| | Ikyu | 전체 평점 | 실험적 (고급 호텔 위주) |
| | Jalan | 전체 평점 | 실험적 (일본어 호텔명 매칭 필요) |
| 액티비티 결합 | Klook | 전체 평점 | 실험적 (평점 위치 확인 필요) |

### 점수 기준이 사이트마다 다른 문제
같은 9.0점도 사이트마다 의미가 다릅니다. 그래서 Stay-at은 다음 원칙을 씁니다.
1. **플랫폼 안에서만 한국인과 전체를 비교**합니다. 같은 플랫폼의 같은 리뷰 표본을 한국인/전체로 나누므로 척도 차이가 상쇄됩니다.
2. 한국인 판별 근거는 리뷰어 국적 > 리뷰 언어 > 본문 한글 여부 순입니다. 어떤 근거를 썼는지는 `kr_basis`에 기록됩니다. (번역되어 노출되는 사이트는 본문 한글 여부가 부정확할 수 있습니다)
3. 사이트 간 비교는 점수 자체가 아니라 **같은 플랫폼의 다른 숙소와 비교한 상대 순위("상위 N%")**로 합니다. 숙소가 8곳 이상 모여야 계산됩니다.
4. 한국인 후기가 20건 미만이면 평점을 계산하지 않습니다.

**한국 플랫폼(실험)**: 트리플, 호텔패스, 인터파크 투어를 추가했습니다. 아직 실제 페이지 구조를 확인하지 못해, 안 읽히면 자동으로 제외됩니다.

**일부러 넣지 않은 곳**
- Hotels.com · Orbitz · Travelocity · ebookers: Expedia와 같은 숙소 ID와 같은 후기 풀을 씁니다. 넣으면 같은 평점이 중복됩니다.
- Kayak · Trivago · HotelsCombined: 다른 사이트의 점수를 모아 보여주는 메타검색이라 독립된 데이터가 아닙니다.
- Priceline(북미 중심), Airbnb(개별 숙소 단위), 네이버·카카오(국내 장소 중심)는 현재 대상 도시에 맞지 않아 보류했습니다.

## 대량으로 돌리기 (오사카 전체 숙소)
```powershell
cd pipeline
# 1) 숙소 목록 모으기 → queue/osaka.csv (다시 실행하면 새 숙소만 추가)
uv run python discover.py --out queue/osaka.csv --max 300 --debug
# 2) 처음 10곳만 수집해서 화면/내용 확인
uv run python batch.py --queue queue/osaka.csv --max-hotels 10 --dry-run --debug
# 3) 만족하면 개수를 늘리고 업로드까지 (끊겨도 다시 실행하면 이어서 진행)
uv run python batch.py --queue queue/osaka.csv --max-hotels 200 --publish
```
- 숙소가 8곳 이상 모이면 홈 화면의 **"한국인이 좋아한 숙소 / 한국인 평가가 낮은 숙소"** 탭이 켜집니다. (한국인 평가 상위 25% / 하위 25%)
- `discover.py --affiliate-from <Creator 제휴 링크>`를 쓰면 그 링크의 추적값을 모든 숙소 링크에 붙입니다. **정말 수익으로 잡히는지 Creator 대시보드에서 먼저 확인하세요.** 확실하지 않으면 Creator에서 만든 링크를 CSV의 `affiliate_url` 칸에 직접 넣으세요. 제휴 링크가 아니면 수집 로그에 경고가 나옵니다.
- 숙소가 수백 곳이 되면 홈은 20곳씩 나눠 보여주고 이름 검색을 지원합니다.

## 5. 자주 겪는 문제

| 증상 | 원인과 해결 |
|---|---|
| 사이트에 내 숙소가 안 보여요 | `--dry-run`으로 돌렸다면 업로드되지 않습니다. 로컬은 `pipeline/out/*.json`이 있으면 `npm run dev`에서 바로 보입니다. Supabase를 쓰는데 안 보이면 `--publish`로 올렸는지, 웹 `.env.local` 값이 맞는지 확인하세요 |
| 숙소가 "(샘플)"만 나와요 | 수집 결과 JSON이 없고 Supabase 설정도 없는 상태입니다. 1번 ①을 먼저 실행하세요 |
| `호텔명을 얻지 못해 중단` | 링크가 숙소 링크가 아니거나 Expedia가 막은 경우입니다. `--debug`로 `out/debug/expedia.html`을 확인하세요 |
| 특정 플랫폼이 `자동 매칭 실패` | 이름이 100% 일치하지 않으면 자동 채택하지 않습니다. `out/<숙소>.json`의 `review_queue`에서 후보를 확인하세요 |
| 한국인 평점이 `None` | 그 플랫폼에서 한국인 후기가 20건 미만이라 평점을 계산하지 않은 것입니다. 한국 플랫폼(여기어때·야놀자) 평점이 보드에 따로 표시됩니다 |
| `SUPABASE_URL ... 건너뜁니다` | `pipeline/.env`가 비어 있습니다. 2번의 2단계를 따라 채우세요 |
| `permission denied for table hotels` | `SUPABASE_SERVICE_KEY`에 anon(publishable) 키가 들어 있거나 권한이 없는 경우입니다. service_role(Secret) 키로 바꾸고 `supabase/migrations/0005_grants.sql`을 SQL Editor에서 실행하세요. 오류 메시지의 `GRANT ... TO anon` 안내는 따르지 마세요(누구나 쓰기 가능해집니다) |
| `(진단:expedia) 받은 JSON ...` 줄이 나와요 | 그 플랫폼에서 리뷰 데이터를 못 찾았다는 뜻입니다. 줄들을 복사해서 알려주면 수집 방식을 맞출 수 있습니다 |

## 6. 폴더 구조

| 경로 | 설명 |
|---|---|
| `app/`, `lib/` | Next.js 웹 (Vercel 배포) |
| `app/api/revalidate` | 새 숙소를 올린 뒤 페이지를 즉시 갱신하는 엔드포인트 |
| `supabase/` | DB 스키마와 마이그레이션 |
| `pipeline/` | 수집 파이프라인 (Python, uv, Playwright) |
| `pipeline/sources.py` | 플랫폼별 수집 코드. 사이트가 바뀌면 여기만 고칩니다 |

```
Expedia 제휴 링크 ─ 호텔명·이미지 파싱
        └─ 플랫폼별 후보 검색 → 이름 검증 → 평점 수집
                └─ 소개 문장 생성 → (JSON 저장 | Supabase 업로드 → 사이트 갱신)
```

## 7. 새 플랫폼·도시 추가
- **플랫폼**: `pipeline/sources.py`의 `PLATFORMS`에 `site`(검색 도메인), `pat`(상세 URL 패턴), `fetch`(평점 읽는 함수)를 추가합니다. 같은 숙소의 해당 사이트 URL 하나만 있으면 패턴을 잡을 수 있습니다.
- **도시**: 같은 명령에 `--city Fukuoka --area 후쿠오카`처럼 바꿔 실행합니다.

## 8. 데이터 원칙
- 리뷰 원문과 작성자 이름은 저장하지 않고, 국적별 집계와 점수만 저장합니다.
- 점수는 10점 만점으로 환산하며, 한국인/전체 비교는 같은 플랫폼 안에서만 같은 기준으로 봅니다.
- 한국인 후기가 20건 미만이면 한국인 평점을 계산하지 않습니다.
- 제휴 링크로 예약이 이뤄지면 수수료를 받는다는 안내를 사이트 하단에 표시합니다. 각 플랫폼의 이용약관을 확인하고 사용하세요.
