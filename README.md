# Stay-at

**한국 여행자가 숙소를 고를 때 실제로 궁금한 것만 모아 보여주는 숙소 큐레이션 플랫폼.**
오사카에서 시작해 도시를 하나씩 넓혀갑니다. 예약은 제휴 링크(Expedia 등)로 연결됩니다.

## 왜 만드나
여러 예약 사이트의 평점은 점수 체계도, 투숙객 구성도 달라서 한눈에 비교하기 어렵습니다.
Stay-at은 같은 숙소의 평점을 플랫폼별로 모아 한 화면에 놓고, "한국인은 어떻게 평가했는지"를 따로 보여줍니다.

## 핵심 기능
- **플랫폼별 평점 보드**: 숙소 하나의 평점을 10점 만점으로 환산해 한 눈금 위에 나란히 보여줍니다. (원: 전체 투숙객, 마름모: 한국인)
- **두 개의 시선**: 같은 플랫폼 안에서 전체 평점과 한국인 평점을 비교합니다. 같은 플랫폼 비교가 불가능하면 "플랫폼 평균 비교"로 표시합니다.
- **국적별 방문 비교**: 어느 나라 투숙객이 얼마나, 몇 점을 줬는지 보여줍니다.
- **가격 흐름**: 세금·서비스료 포함 1박 총액을 쌓아 현재 가격 수준을 보여줍니다. (수집기 연동 예정)
- **자동 등록**: Expedia 제휴 링크 하나로 숙소 등록, 평점 수집, 소개 문장 생성, 사이트 반영까지 진행합니다.

## 지원 도시
오사카 (첫 도시) → 도시 추가 → 숙소 유형 확장(게스트하우스 등) → 대상 언어/국적 확장

## 연동 플랫폼
| 플랫폼 | 가져오는 값 | 상태 |
|---|---|---|
| Expedia | 공식 평점, 이미지, 호텔명/좌표 | 동작 확인 |
| Booking.com | 리뷰어 국적별 점수 → 전체/한국인 평점 | 동작 확인 (한국인 후기가 매우 적어 평점은 표본 20건 이상일 때만 계산) |
| Trip.com, Agoda, Tripadvisor, Google | 전체 평점 | 동작 확인 |
| 여기어때 | 한국 투숙객 평점 | 구현 |
| 야놀자(NOL) | 한국 투숙객 평점 | 구현(구조 검증 중) |
| Agoda 리뷰어 국적 | 같은 플랫폼에서 전체/한국인 비교 | 실험적 |
| Klook, Rakuten Travel, Jalan, 마이리얼트립 | 전체(또는 한국) 평점 | 실험적: 구조 미검증, 실패 시 `--debug`로 확인 |

보류: Hotels.com·Orbitz(Expedia 계열이라 리뷰가 겹칠 수 있음), Priceline(북미 중심), KKday(숙소 중심 아님),
Airbnb(개별 숙소 단위라 호텔 매칭이 어려움), 네이버·카카오(국내 장소 중심, 국내 도시 확장 때 추가).

## 구조
| 경로 | 설명 |
|---|---|
| `app/`, `lib/` | Next.js 웹 (Vercel 배포). Supabase가 없으면 샘플 데이터로 실행 |
| `app/api/revalidate` | 파이프라인이 새 숙소를 올린 뒤 페이지를 즉시 갱신하는 엔드포인트 |
| `supabase/` | DB 스키마, 마이그레이션, 읽기 전용 정책 |
| `pipeline/` | 수집 파이프라인 (Python, uv, Playwright) |

```
Expedia 제휴 링크 ─ 호텔명/이미지 파싱
        └─ 플랫폼별 후보 검색 → 이름 검증 → 평점 수집
                └─ 소개 문장 생성 → Supabase 업로드 → 사이트 페이지 갱신
```

## 실행
웹
```bash
npm install
npm run dev
```
Supabase 연결: `supabase/schema.sql` 실행(기존 DB는 `supabase/migrations/` 순서대로) 후 `.env.local`에 `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `REVALIDATE_SECRET` 설정.

수집
```bash
cd pipeline
uv sync
uv run playwright install chromium
cp .env.example .env
uv run python collect.py --expedia-url <Expedia 제휴 링크> --dry-run --debug   # 수집만
uv run python collect.py --expedia-url <Expedia 제휴 링크> --publish           # 업로드 + 사이트 반영
```

## 새 플랫폼/도시 추가
- 플랫폼: `pipeline/sources.py`의 `PLATFORMS`에 `site`, `pat`(상세 URL 패턴), `fetch`를 추가합니다.
- 도시: 같은 수집 명령에 `--city`, `--area` 옵션만 바꿔 실행합니다.

## 데이터 원칙
- 리뷰 원문과 작성자 이름은 저장하지 않고, 국적별 집계와 점수만 저장합니다.
- 이름이 일치하지 않는 후보는 자동 채택하지 않고 `review_queue`에 남깁니다.
- 점수는 10점 만점으로 환산하되, 한국인/전체 비교는 같은 플랫폼 안에서만 같은 기준으로 봅니다.
- 후기 수가 기준 미달인 숙소는 게시하지 않습니다. (`--publish`로 테스트 시 예외)
- 사이트 하단에 제휴 링크 수수료 안내를 표시합니다. 각 플랫폼의 이용약관을 확인하고 사용하세요.
