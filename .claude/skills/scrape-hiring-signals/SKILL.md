---
name: scrape-hiring-signals
description: Extract hiring signals from job sources. Use when scraping job listings to find companies that are actively hiring.
---

# Scrape Hiring Signals

Extract hiring signals from a job source URL. Identifies companies with new job postings and discovers their open positions.

## Usage

```
/scrape-hiring-signals <url>
```

Examples:
```
/scrape-hiring-signals https://www.builtinnyc.com/jobs
/scrape-hiring-signals https://startups.gallery/jobs
/scrape-hiring-signals https://venturefizz.com/jobs/?filter-featured=1
/scrape-hiring-signals https://www.workatastartup.com/companies
```

## Workflow

### Step 1: EXTRACT

1. Determine the source identifier from the URL (see Source Configuration below)
2. Fetch the page:
   - For HTTP sources: Use WebFetch
   - For JS-rendered sources: Use Playwright (`browser_navigate` + `browser_snapshot`)
   - For API sources (WTTJ): Use WebFetch with the Algolia API endpoint
3. Parse page for companies with job listings
4. Extract for each company:
   - `company_name` — Company posting jobs
   - `company_url` or `careers_url` — Link to their jobs page
   - `company_domain` — Extract from URL if possible
   - `job_count` — Number of jobs listed (if visible on the page)
   - `context` — Any additional info (location, industry, etc.)

**Important:** Extract ALL companies from the page in one pass. Focus on the listing page, not individual job pages.

### Step 2: SAVE RAW

For each extracted company, immediately persist a hiring signal:

```
save_raw_signal(
    company_name=<company_name>,
    company_domain=<extracted domain or null>,
    category="company_hiring",
    signal_type="hiring",
    source=<source_identifier>,
    source_url=<company_careers_url>,
    title="<company_name> is hiring",
    signal_date=<today's date YYYY-MM-DD>,
    data={
        "estimated_job_count": 15,
        "context": "NYC-based fintech startup"
    }
)
```

Track results:
- `created` → add to resolution list with `pending_signal_id`
- `duplicate` → increment `signals_skipped` counter

### Step 3: RESOLVE COMPANIES

For each pending signal:

1. **Search existing companies:**
   ```
   search_companies(query=<company_name>)
   ```
2. **If found:** Use existing `company_id`
3. **If not found:**
   - Extract domain from `company_url` (strip path, get base domain)
   - Call `create_company(domain=<company_domain>)` — triggers Apollo enrichment
   - Use returned `company_id`
4. **If domain unknown:** Leave unresolved for manual linking later

**Do NOT call resolve_pending_signal yet** — we need job discovery data first.

### Step 4: DISCOVER NEW JOBS

For each resolved company, determine if they have NEW jobs:

1. **Get existing jobs:**
   ```
   get_company_jobs(company_id=<company_id>)
   ```
   Store existing job URLs/titles for comparison.

2. **Trigger job discovery:**
   ```
   discover_jobs(company_id=<company_id>)
   ```
   **Wait at least 30 seconds** for the scraper to complete.

3. **Check for new jobs:**
   ```
   get_company_jobs(company_id=<company_id>)
   ```
   Compare against the existing jobs from step 1.

4. **If discover_jobs found nothing new, try manual extraction:**
   - Use WebFetch to read the company's careers page
   - Extract job listings (title, application URL, location, department)
   - Call `save_extracted_jobs(company_id, jobs, career_page_url)` to save them

5. **Calculate new jobs:**
   ```
   new_jobs = current_jobs - existing_jobs  (compare by URL or title)
   ```

6. **If zero new jobs:** Skip this company — do not promote the signal.

### Step 5: PERSIST SIGNALS

For each company with NEW jobs, resolve and promote the pending signal:

```
resolve_pending_signal(
    pending_signal_id=<pending_signal_id>,
    company_id=<company_id>,
    resolution_method="search" or "apollo",
    data={
        "new_job_count": 5,
        "new_job_ids": ["uuid-1", "uuid-2", "uuid-3", "uuid-4", "uuid-5"],
        "jobs": [
            {"title": "Senior Engineer", "location": "NYC"},
            {"title": "Product Manager", "location": "Remote"}
        ]
    }
)
```

The `data` parameter merges with the original signal data before promotion to the `signals` table.

For companies where the company was already known (skipping pending_signals):
```
create_signal(
    company_id=<company_id>,
    company_name=<company_name>,
    company_domain=<domain>,
    category="company_hiring",
    signal_type="hiring",
    source=<source_identifier>,
    source_url=<careers_url>,
    title="<company_name> is hiring (<N> new jobs)",
    signal_date=<today>,
    data={new_job_count, new_job_ids, jobs}
)
```

### Step 6: REPORT

Output a summary table:

```
## Hiring Signal Results

Source: builtin_nyc
URL: https://www.builtinnyc.com/jobs

| Metric | Count |
|--------|-------|
| Companies found | 25 |
| Signals saved to pending | 22 |
| Duplicates skipped | 3 |
| Companies resolved | 20 |
| Companies created (Apollo) | 4 |
| Companies with new jobs | 12 |
| Skipped (no new jobs) | 8 |
| Signals unresolved | 2 |
| Total new jobs discovered | 47 |
```

If there are unresolved signals:
```
### Unresolved Signals
- "Mystery Corp is hiring" — company not found, needs manual linking
```

## Source Configuration

| Source ID | URL | Fetch Method | Notes |
|-----------|-----|--------------|-------|
| `builtin_nyc` | `https://www.builtinnyc.com/jobs` | WebFetch | Same pattern for all BuiltIn regionals |
| `builtin_sf` | `https://www.builtinsf.com/jobs` | WebFetch | |
| `builtin_boston` | `https://www.builtinboston.com/jobs` | WebFetch | |
| `builtin_chicago` | `https://www.builtinchicago.com/jobs` | WebFetch | |
| `builtin_la` | `https://www.builtinla.com/jobs` | WebFetch | |
| `builtin_austin` | `https://www.builtinaustin.com/jobs` | WebFetch | |
| `builtin_seattle` | `https://www.builtinseattle.com/jobs` | WebFetch | |
| `builtin_colorado` | `https://www.builtincolorado.com/jobs` | WebFetch | |
| `startups_gallery` | `https://startups.gallery/jobs` | Playwright | JS-rendered, needs browser |
| `venturefizz` | `https://venturefizz.com/jobs/?filter-featured=1` | WebFetch | Company name from listing |
| `welcometothejungle` | Algolia API | WebFetch (HTTP JSON) | See WTTJ section below |
| `yc` | `https://www.workatastartup.com/companies` | WebFetch (JSON API) | Requires auth, see YC section |

### Source ID Detection

Determine `source` identifier from URL:
- `builtinnyc.com` → `builtin_nyc`
- `builtinsf.com` → `builtin_sf`
- `builtinboston.com` → `builtin_boston`
- `builtinchicago.com` → `builtin_chicago`
- `builtinla.com` → `builtin_la`
- `builtinaustin.com` → `builtin_austin`
- `builtinseattle.com` → `builtin_seattle`
- `builtincolorado.com` → `builtin_colorado`
- `startups.gallery` → `startups_gallery`
- `venturefizz.com` → `venturefizz`
- `welcometothejungle` / `wttj` → `welcometothejungle`
- `workatastartup.com` → `yc`

## Source-Specific Notes

### BuiltIn Regional Sites

All BuiltIn sites follow the same page structure. The jobs page lists companies with their open positions. Extract:
- Company name and logo
- Number of open positions
- Company URL (extract domain from this)

### Welcome to the Jungle (WTTJ)

Uses Algolia search API — no browser needed:

```
POST https://cyn6xfs8ml-dsn.algolia.net/1/indexes/wttj_jobs_production_en/query
Headers:
  x-algolia-application-id: CYN6XFS8ML
  x-algolia-api-key: ae0a81a0e0336e9e34c6e42d0e230e36
Body: {"params": "hitsPerPage=1000&query="}
```

Parse the JSON response for job listings. Group by company to get hiring companies.

### YC (Work at a Startup)

Requires authentication:
- Needs `YC_EMAIL` and `YC_PASSWORD` environment variables
- If not available, skip with a warning
- Uses JSON API that returns company + job data

## Error Handling

| Error | Action | Continue? |
|-------|--------|-----------|
| Page fetch timeout | Retry up to 3 times (2s delay) | No (skip source after retries) |
| Page fetch 404/403 | Log and skip source | No |
| Empty page content | Try Playwright fallback | Yes |
| 0 companies extracted | Log warning, report 0 found | Yes |
| Company resolution fails | Leave signal unresolved | Yes |
| `discover_jobs` timeout | Use manual extraction fallback | Yes |
| `save_extracted_jobs` fails | Log error, skip company | Yes |
| Rate limiting (429) | Wait 60s, retry once | Yes |

## Job Comparison Logic

To determine NEW jobs only:

1. Get existing jobs before discovery: `existing = set(job["url"] for job in get_company_jobs())`
2. After discovery: `current = set(job["url"] for job in get_company_jobs())`
3. New jobs: `new = current - existing`
4. If `len(new) == 0`: skip company, do not create signal
5. If `len(new) > 0`: include in signal data with job details
