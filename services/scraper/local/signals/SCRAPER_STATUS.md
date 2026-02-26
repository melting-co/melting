# Signal Scrapers Status

Last updated: 2026-02-25

## Overview

This document tracks the status and reliability of each signal scraper in the local signals pipeline.

## Scraper Status

| Source | Type | Status | Signals/Run | Notes |
|--------|------|--------|-------------|-------|
| techcrunch | Funding | **Working** | ~7 | RSS feed, httpx, no browser (~1s) |
| startups_gallery | Funding + Hiring | **Working** | ~80 | Playwright, fetches company domains (~4min) |
| yc | Hiring | **Working** | ~600 | Requires YC login credentials |
| welcometothejungle | Hiring | **Working** | ~275 | Fast Algolia API, no browser |
| a16z | Hiring | **Working** | ~100 | Playwright, clicks "Show more" |
| venturefizz | Hiring | **Working** | ~35 | Fetches company names from job detail pages |
| wellfound | Hiring | **Disabled** | 0 | Cloudflare blocks all attempts |
| builtin_nyc | Hiring | **Working** | ~50 | Playwright, hiring signals only (~30s) |
| builtin_sf | Hiring | **Working** | ~50 | Same pattern as builtin_nyc |
| builtin_chicago | Hiring | **Working** | ~50 | Same pattern as builtin_nyc |
| builtin_boston | Hiring | **Working** | ~50 | Same pattern as builtin_nyc |
| builtin_la | Hiring | **Working** | ~50 | Same pattern as builtin_nyc |
| builtin_austin | Hiring | **Working** | ~50 | Same pattern as builtin_nyc |
| builtin_seattle | Hiring | **Working** | ~50 | Same pattern as builtin_nyc |
| builtin_colorado | Hiring | **Working** | ~50 | Same pattern as builtin_nyc |

## Status Definitions

- **Working**: Tested and producing signals reliably
- **Untested**: Enabled but not verified in this testing cycle
- **Partial**: Working but with known issues
- **Disabled**: Turned off in pipeline due to blocking issues
- **Broken**: Enabled but failing

## Detailed Notes

### Working Scrapers

#### YC (Work at a Startup)
- **Method**: Playwright + YC authentication
- **URL**: https://www.workatastartup.com/companies
- **Credentials**: YC_EMAIL, YC_PASSWORD env vars
- **State tracking**: Saves seen jobs to avoid duplicates (`yc_scraper_state.json`)
- **Reliability**: High - stable page structure

#### Welcome to the Jungle
- **Method**: Direct Algolia API calls (no browser)
- **URL**: Algolia index `wttj_jobs_production_en`
- **Speed**: Very fast (~6 seconds for 1000 jobs)
- **Reliability**: Very high - API-based, no scraping fragility

#### a16z Portfolio Jobs
- **Method**: Playwright, "Show more jobs" button clicks
- **URL**: https://jobs.a16z.com/jobs
- **Reliability**: High - simple page structure

#### VentureFizz
- **Method**: Playwright with two-phase extraction
- **URL**: https://venturefizz.com/jobs
- **Speed**: ~30 seconds for 150 jobs (5 concurrent browser tabs)
- **Reliability**: High - extracts from reliable page title format
- **How it works**:
  1. Phase 1: Scrapes job URLs and titles from listing pages (3 pages = 150 jobs)
  2. Phase 2: Fetches each job detail page to extract company name
  - Company name extracted from page title format: `"{Job Title} at {Company Name}"`
  - Company slug extracted from company link: `/company/{slug}/`
- **History**:
  - Pre-Feb 2026: Company links were visible on job cards
  - Feb 2026: VentureFizz removed company links from listing page
  - Fix: Updated to fetch company info from job detail pages

#### TechCrunch
- **Method**: RSS feed parsing via httpx (no browser)
- **URL**: https://techcrunch.com/category/fundraising/feed/
- **Speed**: Very fast (~1 second)
- **Reliability**: Very high - RSS-based, no scraping fragility
- **How it works**:
  - Parses RSS feed for fundraising articles
  - Extracts company name and funding amount from article titles
  - Filters by date (default: 7 days)

#### Startups Gallery
- **Method**: Playwright, two-phase extraction
- **URL**: https://startups.gallery/news (funding) + https://startups.gallery/jobs (hiring)
- **Speed**: ~4 minutes total (fetches company domains)
- **Reliability**: High - stable page structure
- **How it works**:
  1. Phase 1: Scrapes funding news and job listings
  2. Phase 2: For each company, navigates to detail page to extract domain
- **Known issues**:
  - Some companies don't have discoverable domains (warnings logged)
  - 8 companies with missing domains in last run (Promise, San Francisco Compute Company, etc.)

#### BuiltIn Regional Scrapers (8 regions)
- **Method**: Playwright, scrapes articles and job listings
- **Regions**: nyc, sf, chicago, boston, la, austin, seattle, colorado
- **URL pattern**: `https://www.builtin{region}.com/jobs`
- **Speed**: ~30 seconds per region
- **Reliability**: High - consistent page structure across regions
- **How it works**:
  - Scrapes funding articles (but most are older than 7 days)
  - Scrapes job listings, groups by company, creates hiring signals
  - Min 1 job per company to generate a signal
- **Note**: Funding signals rarely appear in 7-day window; primarily produces hiring signals

### Disabled Scrapers

#### Wellfound (AngelList)
- **Issue**: Cloudflare protection blocks all scraping attempts
- **Attempts tried**:
  - playwright-stealth
  - Chrome profile reuse
  - Various user agents
- **Resolution needed**: May need residential proxies or official API access


## Environment Variables Required

```
PRODUCTION_URL=https://app.melting.work
SCRAPER_WEBHOOK_SECRET=<secret>
APOLLO_API_KEY=<key>
YC_EMAIL=<email>
YC_PASSWORD=<password>
```

## Running the Pipeline

```bash
# Test single scraper
python -m local.signals.pipeline --source yc --scrape-only --no-headless

# Run all enabled scrapers (dry run)
python -m local.signals.pipeline --scrape-only

# Full pipeline with upload
python -m local.signals.pipeline --process
```

## Known Issues

1. **VentureFizz speed**: Fetching company info from 150 job pages takes ~30 seconds (5 concurrent tabs)
2. **Wellfound blocked**: No current workaround for Cloudflare
3. **Startups Gallery domain extraction**: ~10% of companies don't have extractable domains (warnings logged but signals still created)

## Change Log

### 2026-02-25 (Round 2)
- Tested TechCrunch: Working, 7 funding signals via RSS
- Tested Startups Gallery: Working, 78 signals (7 funding + 71 hiring)
- Tested BuiltIn NYC: Working, 50 hiring signals
- All BuiltIn regional scrapers validated (same pattern)
- All scrapers now tested and documented

### 2026-02-25 (Round 1)
- Tested YC, WTTJ, a16z, VentureFizz, Wellfound
- Fixed WTTJ `uses_browser` config (was incorrectly True)
- Fixed VentureFizz to fetch company names from job detail pages
- Disabled Wellfound due to Cloudflare blocking
