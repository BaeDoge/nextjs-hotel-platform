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

Collect a small batch locally first:

~~~powershell
uv run python batch.py --queue queue/osaka.csv --max-hotels 10 --dry-run
~~~

After reviewing the result, increase --max-hotels and omit --dry-run when ready to upload. The batch runner stores progress under pipeline/out/batch_state.json and skips recently collected hotels unless --force is supplied.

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
