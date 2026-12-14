# Stay-at

[한국어 문서](README.ko.md)

Stay-at is a hotel-curation platform for Korean travellers. It brings together hotel information, ratings from multiple booking and review services, Korean-language review insights, and nearby-location information to help travellers compare properties before booking.

The project consists of a Next.js website and a Python data-collection pipeline.

## Features

- Collects hotel details, images, and coordinates from Expedia.
- Finds matching properties on supported booking and review platforms.
- Compares overall and Korean-review ratings when a comparable sample is available.
- Analyses Korean-language reviews into satisfaction signals, frequently mentioned strengths, and points to check.
- Extracts selected amenities and nearby places such as stations, convenience stores, and supermarkets.
- Presents hotel lists, detail pages, image galleries, maps, rating comparisons, and FAQs.
- Supports local JSON data for development and Supabase-backed publishing.
- Generates canonical metadata, Open Graph information, structured data, and a sitemap.

## Architecture

~~~text
Expedia hotel URL
       |
       v
Python collection pipeline
  |-- Hotel details, images, coordinates
  |-- Booking/review platform matching
  |-- Korean review collection and analysis
  |-- Amenity and nearby-place extraction
       |
       v
Website-ready hotel JSON
       |
       +-------------------+
       |                   |
       v                   v
 Local JSON files       Supabase
       |                   |
       +---------+---------+
                 |
                 v
          Next.js website
                 |
                 v
            Vercel
~~~

## Technology

| Area | Technology |
| --- | --- |
| Website | Next.js 15, React 19, TypeScript |
| Data storage | Local JSON, Supabase |
| Collection | Python 3.11+, uv, Playwright |
| Matching | RapidFuzz |
| Location data | OpenStreetMap |
| Deployment | Vercel |

## Data sources

Expedia is the starting point for hotel identity and property details. The collector then searches supported booking and review services, including Booking.com, Trip.com, Agoda, Tripadvisor, Google Maps, Yeogi, Yanolja, and Naver Blog/Café.

Additional adapters are available for selected services such as Rakuten Travel, Jalan, Ikyu, Klook, Triple, and Hotelpass. Availability depends on each provider's current page structure and matching quality. A source is included only when the collector can identify a sufficiently reliable hotel match and retrieve usable data.

## Requirements

- Node.js and npm
- Python 3.11 or later
- uv
- Google Chrome or Chromium for Playwright collection
- Optional: a Supabase project
- Optional: Naver Search API credentials for Korean-language review collection

## Run locally

### 1. Collect one hotel

From the repository root:

~~~powershell
cd pipeline
uv sync
uv run playwright install chromium
Copy-Item .env.example .env
uv run python collect.py --expedia-url "<Expedia hotel or Creator link>" --dry-run
~~~

The collector writes run output under pipeline/out and, by default, creates a website-ready JSON file under the repository's data/hotels directory. The dry-run option skips the Supabase upload.

Optional Naver Search API credentials can be added to pipeline/.env:

~~~dotenv
NAVER_CLIENT_ID=your_client_id
NAVER_CLIENT_SECRET=your_client_secret
~~~

### 2. Start the website

Return to the repository root:

~~~powershell
cd ..
npm ci
Copy-Item .env.example .env.local
npm run dev
~~~

Open http://localhost:3000.

When Supabase is not configured, the website reads local JSON data from data/hotels and pipeline/out. This mode is useful for reviewing collection results before publishing.

## Publish with Supabase

1. Create a Supabase project.
2. For a new database, run supabase/schema.sql in the Supabase SQL Editor. For an existing database, apply the migrations in supabase/migrations/ in order, including 0008_published_hotel_children_rls.sql.
3. Configure the collector environment in pipeline/.env.
4. Configure the website environment in the repository-root .env.local.
5. Run the collector without --dry-run to upload data. Use --publish only when intentionally bypassing the normal quality threshold for a test or controlled update.

Collector variables:

| Variable | Purpose |
| --- | --- |
| SUPABASE_URL | Supabase project URL |
| SUPABASE_SERVICE_KEY | Server-side service-role/secret key used by the collector |
| SITE_URL | Deployed website URL used for on-demand revalidation |
| REVALIDATE_SECRET | Shared secret sent in the X-Revalidate-Secret request header |
| NAVER_CLIENT_ID, NAVER_CLIENT_SECRET | Optional Naver Search API credentials |
| LLM_URL, LLM_MODEL | Optional OpenAI-compatible endpoint for Korean hotel-name conversion |

Website variables:

| Variable | Purpose |
| --- | --- |
| NEXT_PUBLIC_SUPABASE_URL | Supabase project URL |
| NEXT_PUBLIC_SUPABASE_ANON_KEY | Public read-only Supabase client key |
| NEXT_PUBLIC_SITE_URL | Canonical website origin |
| REVALIDATE_SECRET | Shared secret for on-demand revalidation |
| NEXT_PUBLIC_GOOGLE_VERIFICATION | Optional Google Search Console verification |
| NEXT_PUBLIC_NAVER_VERIFICATION | Optional Naver Search Advisor verification |

Never expose SUPABASE_SERVICE_KEY through a NEXT_PUBLIC_ variable or commit real credentials. Public clients can read published hotel information and rating aggregates; collection writes use the server-side service key.

## Collect multiple hotels

Discover hotels into a CSV queue:

~~~powershell
cd pipeline
uv run python discover.py --out queue/osaka.csv --max 300
~~~

<<<<<<< HEAD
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
=======
Collect a small batch locally first:

~~~powershell
uv run python batch.py --queue queue/osaka.csv --max-hotels 10 --dry-run
~~~

After reviewing the result, increase --max-hotels and omit --dry-run when ready to upload. The batch runner stores progress under pipeline/out/batch_state.json and skips recently collected hotels unless --force is supplied.
>>>>>>> a411164ecaa08641a42458c3a2c1476fe1bfcfc5

For another city, provide its Expedia region ID and destination:

~~~powershell
uv run python discover.py --region-id <region-id> --destination "<city, region, country>" --out queue/city.csv --max 300
~~~

## Affiliate links

Use an Expedia Creator affiliate link when collecting a property. The collector records the supplied affiliate URL for the booking action.

The relink.py utility can apply tracking parameters from a Creator link to existing Expedia property URLs. Preview changes first with --dry-run, then verify that clicks are attributed correctly in the Creator dashboard before relying on the links.

## Data handling

- Korean review text is used during analysis and is not written to the website's hotel JSON records.
- Stored review information consists of aggregated ratings, sample counts, sentiment proportions, and keyword/aspect counts.
- Hotel information, platform ratings, image URLs, selected amenity facts, and nearby-place aggregates are stored in website data.
- Review samples and platform coverage can differ by property. A missing score means the required data or sample threshold was not available.

## Search and deployment

Hotel detail pages include canonical metadata, Open Graph information, Hotel and BreadcrumbList structured data, robots.txt, and sitemap.xml.

For Vercel deployment, configure the website environment variables in the Vercel project settings and connect the repository. For local JSON publishing, commit the intended data/hotels records and public/hotels images, then push to the connected branch.

## Repository layout

~~~text
app/                    Next.js routes and UI
lib/                    Hotel data loading and review insights
public/hotels/          Website hotel images
data/hotels/            Website-ready hotel JSON
supabase/               Schema and database migrations
pipeline/               Python collection, matching, and analysis tools
~~~

## Operational notes

- Provider page layouts and access rules can change. Review collection logs when a source stops returning data.
- The collector does not attempt to bypass CAPTCHA or access controls. Use the interactive browser flow when a provider requests manual verification.
- Rating scales differ between platforms. Cross-platform ratings are contextual signals, not directly equivalent scores.
- Korean-review sentiment is a keyword-based estimate, not a replacement for reading the original reviews.
- Check provider terms and image-use conditions before redistributing collected material.

## License

See the repository's LICENSE file, if present, for applicable terms.
