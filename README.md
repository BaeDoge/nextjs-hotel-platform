# Stay-at

[Website](https://naedonstay.vercel.app/) · [한국어 문서](README.ko.md)

Stay-at is a hotel research platform for Korean travellers. It combines accommodation information, ratings across travel and review platforms, Korean-language review insights, and nearby-place information.

The website uses Next.js. The Python collection pipeline uses Expedia as the starting point and Playwright for browser-driven collection. **Every property added to the website must have a valid Expedia Creator tracked affiliate link.**

![Stay-at hotel discovery homepage](docs/images/stay-at-home.png)

## Collection menu

Run the menu from the pipeline directory:

~~~bash
uv run python manage.py
~~~

Use the Up/Down arrow keys and Enter.

| Menu | Purpose |
| --- | --- |
| Collect one hotel | Enter an Expedia property URL or an existing Creator tracked link. A normal Expedia URL triggers affiliate-link generation first. |
| Automatically collect a destination | Enter a city such as Osaka. The default run is a review-only test: it does not upload to Supabase, generate website data, download images, or push Git changes. Explicitly choose the production collection mode only after reviewing the candidates. |
| Refresh existing hotels | Re-collect older records that already have tracked affiliate links. |
| Delete registered hotels | Search local and Supabase records by region or name, review the selected property, and confirm deletion. Local JSON and image assets are backed up first. |
| Recent collection results | Review recent outcomes and success/failure counts. |
| Run tests | Execute the pipeline regression tests. |
| Batch repository push | Review changed hotel records grouped by hotel slug, then type `PUSH` to commit and push only hotel JSON and image paths. It stops if unrelated files are already staged. |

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
| SUPABASE_SECRET_KEY | Preferred server-side secret key for collector writes; takes precedence over the legacy variable |
| SUPABASE_SERVICE_KEY | Legacy server-side key name, retained for compatibility |
| SITE_URL | Deployed website URL for on-demand revalidation |
| REVALIDATE_SECRET | Shared secret for the revalidation endpoint |
| SITE_SSL_VERIFY | Verify HTTPS certificates for Vercel cache revalidation (default true; set false only on a trusted corporate network) |
| REVIEW_LLM_BASE_URL, REVIEW_LLM_API_KEY | Optional direct OpenAI-compatible endpoint for review translation and classification; preferred over OmniRoute when configured |
| OMNIROUTE_BASE_URL, OMNIROUTE_API_KEY | Compatibility endpoint and key used when the direct review LLM endpoint is not configured |
| OMNIROUTE_MODEL | Local translation model name |
| REVIEW_LLM_MODEL | Optional model ID for the direct review LLM endpoint |
| OMNIROUTE_TIMEOUT | Per-translation-batch request timeout in seconds (default 120) |
| OMNIROUTE_BATCH_SIZE | Maximum reviews per translation batch (default 4, maximum 12) |
| OMNIROUTE_REVIEW_MAX_CHARS | Maximum input characters per review (default 1200) |
| OMNIROUTE_BATCH_MAX_CHARS | Maximum total review text characters per batch (default 2400) |
| OMNIROUTE_MAX_TOKENS | Upper bound for translation output tokens (default 3200; lower for shorter batches) |
| AUTO_PUSH | Enables the guarded hotel-data Git push workflow; `AUTO_GIT_DEPLOY` remains supported for compatibility |
| AUTO_GIT_BRANCH | Branch allowed for automatic pushes, normally `main` |
| ADMIN_EMAILS | Comma-separated allowlist for the Supabase-authenticated `/admin` page |
| KAKAO_REST_API_KEY | Optional Kakao search API key |
| LLM_URL, LLM_MODEL | Optional OpenAI-compatible endpoint for Korean name conversion |

Foreign-language reviews are translated in small batches by the optional local OmniRoute endpoint. The default batch is limited to four reviews and 2,400 total input characters to reduce local inference timeouts. Every batch prints its progress and failure reason. If the model still times out, try `OMNIROUTE_BATCH_SIZE=2` and `OMNIROUTE_BATCH_MAX_CHARS=1200`. The timeout applies to each batch request, not to the entire collection.

Never commit real credentials. Never expose SUPABASE_SECRET_KEY or SUPABASE_SERVICE_KEY through a `NEXT_PUBLIC_` variable. The service/secret key belongs only in server-side collection and worker environments.

## Review publication quality gate

A hotel is eligible for registration only when all of these conditions are met:

- At least three matched platforms each show at least 20 reviews.
- At least three platforms each provide at least 20 review-text samples.
- The review-collection success rate is at least 50% of eligible platforms.
- At least 100 review-text samples are collected in total.

Results below the threshold are stored under `pipeline/out/quarantine/`. They are not written to `data/hotels/`, uploaded to Supabase, or included in website deployment data. An existing valid record with the same hotel slug is preserved. A valid Expedia Creator tracked link is also mandatory before registration.

## Supabase data source and publishing

In production, Supabase is the single source of truth for website hotel data. If a configured Supabase query fails, the site reports the error; if the query succeeds with zero rows, it does not silently fall back to local JSON. The local JSON fallback is used only for local development when Supabase environment variables are absent.

The collector writes only records that pass the review quality gate and affiliate-link validation. Local `data/hotels/` JSON and `public/hotels/` images remain useful for development and versioned data work, but they are not a production fallback when Supabase is configured.

`AUTO_PUSH=true` enables the guarded Git workflow (the legacy `AUTO_GIT_DEPLOY` setting is still accepted). The `manage.py` menu also provides a batch push option: it groups changed hotel files by slug, shows the affected properties, and commits only hotel JSON and image paths after the user types `PUSH`. If unrelated files are staged, the operation stops rather than including them.

## Admin page and local worker

The `/admin` page uses Supabase Auth and the `ADMIN_EMAILS` allowlist. Administrators can search hotel records, show or hide a property, request a refresh, and inspect recent page-view and affiliate-click event counts, queued jobs, and recent job status. These event counts are not unique-visitor analytics.

Refresh requests are written to the Supabase `admin_jobs` queue. Run `uv run python worker.py` from `pipeline/` to let the local worker process jobs using the collection browser and configured local LLM. The production website does not run the browser collection worker itself.

`uv run python reset_data.py` is a destructive maintenance operation. It backs up the current hotel data before resetting hotel records and local hotel assets; review the script and backup destination before running it.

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
  worker.py              Local worker for Supabase admin jobs
  reset_data.py           Backup-first hotel data reset utility
  images.py              Automatic property image downloads
  tests/                 Pipeline regression tests
  out/                   Internal queues, runtime records, and diagnostics (Git-ignored)
.github/workflows/       Automated tests
~~~

## Architecture

![Stay-at collection and publishing pipeline](docs/diagrams/hotel-research-pipeline.svg)

The Python pipeline validates an Expedia Creator tracked link, collects property details and review-platform data, and applies a review-text quality gate before publication. Production reads hotel data from Supabase. The admin page places refresh requests in a database queue, while a local Python worker performs browser collection and local-LLM processing.

## Data handling

- Full review corpora are not stored in website hotel records.
- Aggregated ratings, sample counts, topic counts, and satisfaction proportions are stored.
- Review sentiment is classified by a local LLM using the context of the full review and its topic-level comments. Overall sentiment and topic sentiment are stored separately as `positive`, `negative`, `mixed`, or `neutral`; these results describe the collected sample, not every guest. Existing records are not automatically reclassified, so refresh or recollect hotels to populate the newer classification version.
- The pipeline does not bypass CAPTCHA or access controls. Check provider terms before redistributing third-party data or images.
