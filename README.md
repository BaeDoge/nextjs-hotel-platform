# Stay-at

[한국어 README](README.ko.md) · [Live website](https://naedonstay.vercel.app/)

Stay-at is a hotel research and comparison platform designed around the questions Korean travellers ask before booking. It combines property information, ratings from supported travel services, Korean-language review analysis, and nearby-place data in one view.

The project includes a Next.js website and a Python collection pipeline. The pipeline supports individual collection, destination-based discovery, batch processing, data refresh, and a keyboard-driven terminal menu.

## Product capabilities

- **Hotel information:** collects property names, images, coordinates, selected amenities, and check-in details from Expedia pages.
- **Cross-platform comparison:** searches supported booking and review services for the same property and records overall and Korean-review ratings where comparable data is available.
- **Korean-review insights:** analyses review language, satisfaction signals, and frequently mentioned topics such as cleanliness, noise, water pressure, parking, Wi-Fi, and breakfast.
- **Evidence-aware summaries:** can retain a small number of short Korean review excerpts for topic-level context when explicitly enabled.
- **Location context:** adds nearby stations, convenience stores, supermarkets, and other points of interest from OpenStreetMap.
- **Destination browsing:** groups properties by country and region, with hotel detail pages, rating comparisons, maps, image galleries, and FAQs.
- **Collection operations:** supports hotel discovery, resumable batch collection, refresh runs, affiliate-link maintenance, and collection-state reporting.

## Architecture

~~~text
Expedia property page / Creator link
                 |
                 v
       Python collection pipeline
       |-- Property details and images
       |-- Booking/review source matching
       |-- Korean review collection
       |-- Topic and sentiment analysis
       |-- Amenities and nearby places
                 |
                 v
       Local hotel JSON + image assets
                 |
          +------+------+
          |             |
          v             v
     Local website   Supabase
          |             |
          +------+------+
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
| Data access | Local JSON, Supabase |
| Collection | Python 3.11+, uv, Playwright |
| Property matching | RapidFuzz |
| Location data | OpenStreetMap |
| Testing | Python unittest, GitHub Actions |
| Deployment | Vercel |

## Data sources and coverage

Expedia is used as the starting point for property identity and core details. The collector includes adapters for services such as Booking.com, Trip.com, Agoda, Tripadvisor, Google Maps, Yeogi, Yanolja, Rakuten Travel, Triple, Hotelpass, and Interpark. Additional adapters are available for selected services, including Klook, MyRealTrip, Ikyu, and Jalan.

Naver and Kakao search can provide additional Korean-language content when the corresponding API credentials are configured.

Source coverage varies by property and provider. A platform is included only when the collector can find a sufficiently reliable property match and retrieve usable information. A missing rating or review count indicates unavailable or insufficient data; it is not interpreted as a negative rating.

## Getting started

### Requirements

- Node.js 20 or later and npm
- Python 3.11 or later
- [uv](https://docs.astral.sh/uv/)
- Google Chrome or Chromium for Playwright collection
- A Supabase project (optional)
- Naver Search API credentials (optional)

### Run the website

From the repository root:

~~~bash
npm ci
npm run dev
~~~

Create `.env.local` from `.env.example` when configuring Supabase or a custom site URL. The development server is available at [http://localhost:3000](http://localhost:3000).

When Supabase is not configured, the website can read local records from `data/hotels/` and `pipeline/out/`.

### Set up the collection pipeline

From the repository root:

~~~bash
cd pipeline
uv sync
uv run playwright install chromium
~~~

Copy `.env.example` to `.env` and add the credentials required for the sources you intend to use.

Start the interactive controller:

~~~bash
uv run python manage.py
~~~

The terminal menu supports **Up/Down arrow keys and Enter**. Press Q to return or exit. It provides shortcuts for individual collection, destination discovery, discovery followed by batch collection, batch runs, refreshes, affiliate-link maintenance, the Creator Toolbox image utility, Naver API checks, batch-state reports, and tests.

The individual command-line scripts remain available and accept their existing arguments.

## Pipeline commands

Run these commands from the `pipeline/` directory.

Collect one property and save local JSON without uploading to Supabase:

~~~bash
uv run python collect.py --expedia-url "<Expedia property or Creator link>" --dry-run --evidence
~~~

Discover properties for a destination and write them to a CSV queue:

~~~bash
uv run python discover.py --region-id <region-id> --destination "<city, region, country>" --out queue/city.csv --max 300
~~~

Collect properties from a queue:

~~~bash
uv run python batch.py --queue queue/city.csv --max-hotels 10 --dry-run
~~~

Refresh existing properties:

~~~bash
uv run python refresh.py --older-than 14 --max-hotels 20 --dry-run
~~~

Maintain affiliate links for existing website records:

~~~bash
uv run python links.py todo
uv run python links.py apply
~~~

Check Naver Search API credentials and run the test suite:

~~~bash
uv run python check_naver.py
uv run python -m unittest discover -s tests -v
~~~

The batch runner stores resumable progress and per-stage outcomes in `pipeline/out/batch_state.json`. Runtime output, debug captures, and temporary files under `pipeline/out/` are excluded from Git.

### Local collection and Supabase publishing

By default, a collection run writes a raw JSON record under `pipeline/out/` and a website-ready record under `data/hotels/`. The `--dry-run` option skips Supabase writes but still creates local files. Local JSON changes reach the deployed website when the intended data and image assets are committed and pushed to the connected deployment branch.

To upload through Supabase, configure the collector environment variables and run without `--dry-run`. The collector applies a publication quality threshold. The `--publish` flag explicitly bypasses that threshold and should be reserved for controlled tests or reviewed updates.

## Expedia Creator affiliate links

The Expedia Travel Creator Program currently states that it does not provide API access. Tracked links are created while signed in through the Creator Toolbox or Link Builder; they should not be fabricated by adding guessed tracking parameters.

- [Expedia Creator Program: API access](https://help.creator.expediagroup.com/hc/en-us/articles/33222360022295-Do-you-offer-API-access)
- [How to create affiliate links](https://help.creator.expediagroup.com/hc/en-us/articles/13164069784727-How-do-I-create-Affiliate-Links)

The discovery script adds standard Expedia property URLs to the queue and leaves `affiliate_url` empty. Add the tracked Creator link to the corresponding queue row before relying on affiliate attribution. The `links.py` helper can prepare and apply link updates for existing website records and matching queue entries.

## Configuration

### Collection environment: `pipeline/.env`

| Variable | Purpose |
| --- | --- |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_SERVICE_KEY` | Server-side service-role or secret key for collection writes |
| `SITE_URL` | Deployed website URL for on-demand revalidation |
| `REVALIDATE_SECRET` | Shared secret for the revalidation endpoint |
| `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` | Optional Naver Search API credentials |
| `NAVER_API` | Naver API mode: `hub` or `legacy` |
| `KAKAO_REST_API_KEY` | Optional Kakao search API key |
| `LLM_URL`, `LLM_MODEL` | Optional OpenAI-compatible endpoint for Korean name conversion |

### Website environment: repository-root `.env.local`

| Variable | Purpose |
| --- | --- |
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Public read-only Supabase client key |
| `NEXT_PUBLIC_SITE_URL` | Canonical website origin |
| `REVALIDATE_SECRET` | Shared secret for on-demand revalidation |
| `NEXT_PUBLIC_GOOGLE_VERIFICATION` | Optional Google Search Console verification |
| `NEXT_PUBLIC_NAVER_VERIFICATION` | Optional Naver Search Advisor verification |

Never expose `SUPABASE_SERVICE_KEY` through a `NEXT_PUBLIC_` variable or commit real credentials.

For a new Supabase project, use `supabase/schema.sql`. For an existing database, apply the SQL migrations in `supabase/migrations/` according to the project's migration history.

## Data handling and limitations

- Review text is used for analysis and is not stored as a full review corpus in website hotel records.
- Aggregated ratings, sample counts, topic counts, and satisfaction proportions are stored. The optional `--evidence` flag stores a limited set of short Korean-language excerpts for selected topics.
- Korean-review identification depends on the fields available from each source. The collection record retains the basis used for classification where available.
- Review sentiment is keyword- and pattern-based. It represents observed trends and should not be treated as a definitive assessment of an individual review.
- Provider rating scales, review samples, and collection availability differ. Cross-platform figures are comparison signals, not perfectly equivalent measurements.
- Collection respects provider access controls and does not attempt to bypass CAPTCHA or other access restrictions. Review provider terms and image-use conditions before redistributing source material.

## Repository structure

~~~text
app/                    Next.js routes and UI
lib/                    Hotel data loading, region grouping, and review insights
data/hotels/             Website-ready hotel JSON
public/hotels/           Website hotel images
supabase/                Database schema and migrations
pipeline/
  manage.py              Keyboard-driven terminal controller
  collect.py             Single-property collection
  discover.py            Destination search and queue creation
  batch.py               Resumable queue processing
  refresh.py             Existing-property refresh
  links.py               Affiliate-link queue and updates
  tools/                 Creator Toolbox utilities
  queue/                 CSV collection queues
  tests/                 Pipeline regression tests
  out/                   Runtime records and diagnostics (Git-ignored)
.github/workflows/       Automated pipeline tests
~~~
