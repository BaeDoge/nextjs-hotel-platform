# Stay-at

[한국어 문서](README.ko.md) · [Website](https://naedonstay.vercel.app/)

Stay-at is an accommodation research platform that brings together property information, ratings and review insights from multiple sources, and nearby-place information in a single browsing experience.

The project combines a Next.js web application with a Python-based data collection and analysis pipeline.

## Features

- Browse accommodation details, images, locations, and amenities.
- Compare ratings and review summaries from multiple platforms.
- Explore topic-level insights from available Korean-language reviews.
- View nearby transport, shops, and amenities using map-based information.
- Discover properties by region and inspect location information on a map.
- Apply source validation, property matching, duplicate checks, and review-data quality checks before information is included.

## Data Workflow

```text
Property and review information
             │
             ▼
Python data pipeline
  ├── Collection and normalisation
  ├── Property matching
  ├── Duplicate and quality checks
  └── Korean-language review analysis
             │
             ▼
Validated accommodation data
             │
             ▼
Next.js application
  ├── Regional discovery
  ├── Property detail pages
  ├── Review insights
  └── Nearby-place and map views
```

## Technical Contributions

### Multi-source data normalisation

Property records from different sources do not always use the same names, fields, or formats. The collection pipeline normalises these records and applies matching checks to reduce duplicate entries.

### Review processing and insights

The pipeline organises review information in a common structure and analyses available Korean-language review content by topic. The website presents aggregated information and topic-level insights to make large amounts of review data easier to compare.

### Nearby-place context

Location data is combined with open map information to show useful nearby places such as stations, shops, and amenities alongside accommodation details.

### Web application

The website is built with Next.js and React, with Supabase used for application data. The Python pipeline uses browser automation and data-processing libraries to collect, validate, and prepare accommodation information.

## Technology

- **Frontend:** Next.js 15, React 19, TypeScript
- **Data and storage:** Supabase
- **Collection:** Python 3.11+, Playwright
- **Data processing:** RapidFuzz and Python data-processing utilities
- **Review insights:** LLM-assisted text analysis
- **Location context:** Open map data

## Local Development

Install web dependencies from the repository root:

```bash
npm ci
npm run dev
```

The Python pipeline dependencies are managed separately under `pipeline/`. Account-specific configuration, authentication material, internal operation commands, and production maintenance procedures are intentionally excluded from this public README.

## Project Takeaways

This project gave me experience with multi-source data collection, property matching, duplicate prevention, review-text analysis, map-based exploration, and connecting a Python processing pipeline to a modern web application.

The core challenge was not simply collecting more records, but making records from different sources consistent and keeping low-quality or ambiguous data out of the user-facing experience.
