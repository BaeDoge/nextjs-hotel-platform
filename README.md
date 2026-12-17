# Stay-at

[Website](https://naedonstay.vercel.app/) · [한국어 문서](README.ko.md)

Stay-at is a hotel research platform for Korean travellers. It combines accommodation information, ratings across travel and review platforms, Korean-language review insights, and nearby-place information.

The website uses Next.js. The Python collection pipeline uses Expedia as the starting point and Playwright for browser-driven collection. **Every property added to the website must have a valid Expedia Creator tracked affiliate link.**

![Stay-at hotel discovery homepage](https://raw.githubusercontent.com/BaeDoge/backup/main/261217_images_and_trouble/hotel-platform/main.png)

## Collection menu

Run the menu from the pipeline directory:

~~~bash
uv run python manage.py
~~~

Use the Up/Down arrow keys and Enter.

| Menu | Purpose |
| --- | --- |
| Collect one hotel | Enter an Expedia property URL or an existing Creator tracked link. A normal Expedia URL triggers affiliate-link generation first. |
| Automatically collect a destination | Enter a city such as Osaka. The pipeline finds Expedia recommended properties, creates tracked links, and collects only properties where a tracked link is retrieved. |
| Refresh existing hotels | Re-collect older records that already have tracked affiliate links. |
| Delete registered hotels | Search local and Supabase records by region or name, review the selected property, and confirm deletion. Local JSON and image assets are backed up first. |
| Recent collection results | Review recent outcomes and success/failure counts. |
| Run tests | Execute the pipeline regression tests. |

Temporary CSV queues and browser launch are handled internally. You do not need to select queue files or start Chrome manually.

## One-time Expedia Creator Toolbox setup

The automation browser stores its session in pipeline/.browser-profile. On the first run, sign in to your Expedia Group Travel Creator Program account in the browser and complete this setup once:

1. In the Creator dashboard, switch **Tool Settings** to On.
2. Open the **Creator Toolbox** tab and select Expedia.
3. Click **Open Creator Toolbox**.
4. Return to the terminal and press Enter.

After setup, the pipeline opens property pages and clicks **Get Link**, then checks the tracked URL copied to the clipboard. You may need to repeat setup if the session expires or the Toolbox is disabled.

Official Expedia instructions:
- [Activate Creator Toolbox on the web](https://help.creator.expediagroup.com/hc/en-us/articles/18048768072855-How-do-I-activate-the-Creator-Toolbox-on-the-web)
- [Create and copy an affiliate link with Get Link](https://help.creator.expediagroup.com/hc/en-us/articles/18048954202391-How-to-create-and-copy-an-affiliate-link)

**A property is skipped unless a tracked link is successfully retrieved.** A normal Expedia URL is never treated as an affiliate link. The pipeline does not bypass CAPTCHA or access controls.

## Collected information

- Expedia property name, images, coordinates, amenities, and check-in details
- Ratings and reviews from supported services such as Booking.com, Trip.com, Agoda, Tripadvisor, Google Maps, Yeogi, Yanolja, and Rakuten Travel
- Topic-level insights from available Korean-language reviews
- Nearby stations, stores, and amenities from OpenStreetMap

Property images are downloaded automatically during normal hotel collection. The separate Creator Toolbox image crawler has been removed.

Korean-language review search can use the Kakao integration when configured. The Naver Search API integration has been removed from the pipeline. NEXT_PUBLIC_NAVER_VERIFICATION is retained because website ownership verification is separate from the Naver Search API.

## Setup

Requirements: Node.js 20+, Python 3.11+, uv, and Playwright Chromium or Google Chrome.

~~~bash
cd pipeline
uv sync
uv run playwright install chromium
cp .env.example .env
uv run python manage.py
~~~

On Windows PowerShell, use Copy-Item .env.example .env to copy the environment template.

Run the website from the repository root:

~~~bash
npm ci
npm run dev
~~~

## Direct commands

Run these from pipeline:

~~~bash
uv run python collect.py --expedia-url "<Expedia property URL or Creator tracked link>"
uv run python -m unittest discover -s tests -v
~~~

discover.py and batch.py are internal steps invoked by the destination menu. Normal operation does not require editing or selecting CSV files.

## Environment

pipeline/.env:

| Variable | Purpose |
| --- | --- |
| SUPABASE_URL | Supabase project URL |
| SUPABASE_SERVICE_KEY | Server-side service-role or secret key for collector writes |
| SITE_URL | Deployed website URL for on-demand revalidation |
| REVALIDATE_SECRET | Shared secret for the revalidation endpoint |
| SITE_SSL_VERIFY | Verify HTTPS certificates for Vercel cache revalidation (default true; set false only on a trusted corporate network) |
| OMNIROUTE_BASE_URL, OMNIROUTE_API_KEY | Optional local OpenAI-compatible endpoint for foreign-language review translation |
| OMNIROUTE_MODEL | Local translation model name |
| OMNIROUTE_TIMEOUT | Per-translation-batch request timeout in seconds (default 120) |
| OMNIROUTE_BATCH_SIZE | Maximum reviews per translation batch (default 4, maximum 12) |
| OMNIROUTE_REVIEW_MAX_CHARS | Maximum input characters per review (default 1200) |
| OMNIROUTE_BATCH_MAX_CHARS | Maximum total review text characters per batch (default 2400) |
| OMNIROUTE_MAX_TOKENS | Upper bound for translation output tokens (default 3200; lower for shorter batches) |
| KAKAO_REST_API_KEY | Optional Kakao search API key |
| LLM_URL, LLM_MODEL | Optional OpenAI-compatible endpoint for Korean name conversion |

Foreign-language reviews are translated in small batches by the optional local OmniRoute endpoint. The default batch is limited to four reviews and 2,400 total input characters to reduce local inference timeouts. Every batch prints its progress and failure reason. If the model still times out, try `OMNIROUTE_BATCH_SIZE=2` and `OMNIROUTE_BATCH_MAX_CHARS=1200`. The timeout applies to each batch request, not to the entire collection.

Never commit real credentials. Never expose SUPABASE_SERVICE_KEY through a NEXT_PUBLIC_ variable.

## Data and publishing

Collection results are written under pipeline/out/ and website-ready JSON is stored in data/hotels/. Hotel images are downloaded to public/hotels/. Local changes reach the deployed site after the intended JSON and image files are committed and pushed.

When Supabase is configured, the collector uploads the results. Records are published only when they pass the publication quality threshold. A property without a valid tracked affiliate link is stopped before local hotel-data creation or Supabase upload.

## Repository structure

~~~text
app/                    Next.js routes and UI
lib/                    Hotel data, region grouping, and review insights
data/hotels/             Website-ready records with tracked affiliate links
public/hotels/           Website hotel images
supabase/                Database schema and migrations
pipeline/
  manage.py              Simplified terminal menu
  affiliate.py           Creator link generation and validation
  collect.py             Single-property collection
  discover.py            Destination search and tracked-link generation
  batch.py               Internal batch collection
  refresh.py             Existing-property refresh
  images.py              Automatic property image downloads
  tests/                 Pipeline regression tests
  out/                   Internal queues, runtime records, and diagnostics (Git-ignored)
.github/workflows/       Automated tests
~~~

## Architecture

![Stay-at collection and publishing pipeline](docs/diagrams/hotel-research-pipeline.svg)

The Python pipeline validates an Expedia Creator tracked link before creating a website record. It then collects property details, review-platform signals, and nearby-place information; selected foreign-language review text can be translated by a local OmniRoute endpoint. A quality gate controls publication to the Next.js site and Supabase.

## Data handling

- Full review corpora are not stored in website hotel records.
- Aggregated ratings, sample counts, topic counts, and satisfaction proportions are stored.
- Review sentiment is keyword- and pattern-based and should be treated as an overall trend.
- The pipeline does not bypass CAPTCHA or access controls. Check provider terms before redistributing third-party data or images.
