---
name: scrape-hiring-signals
description: Extract hiring signals from job sources. Use when scraping job listings to find companies that are actively hiring.
---

# Scrape Hiring Signals

Extract hiring signals from a job source. Uses the local signal scraper (`scripts/scrape_signals.py`) for extraction + DB insertion, then resolves companies and discovers jobs.

## Usage

```
/scrape-hiring-signals <source>
```

Examples:
```
/scrape-hiring-signals builtin_nyc
/scrape-hiring-signals venturefizz
/scrape-hiring-signals welcometothejungle
/scrape-hiring-signals startups_gallery_jobs
```

## Workflow

### Step 1: SCRAPE

Run the local signal scraper to extract and save pending signals in one step:

```bash
source venv/bin/activate
python scripts/scrape_signals.py --source <source> --days 7
```

This handles:
- Fetching the source (Playwright for browser sources, httpx for API/RSS sources)
- Parsing job listings and grouping by company
- Deduplicating against existing pending_signals
- Inserting new signals into the prod `pending_signals` table

The script outputs a summary with inserted/skipped counts. Note the number of signals inserted.

**Dry run first** (optional): Add `--dry-run` to preview signals without saving.

### Step 2: GET PENDING SIGNALS

Retrieve the unresolved pending signals that were just inserted:

```
get_pending_signals(source=<source>, status="pending")
```

This returns signals with `pending_signal_id`, `company_name`, and `data` for each.

### Step 3: RESOLVE COMPANIES

For each pending signal:

1. **Search existing companies:**
   ```
   search_companies(query=<company_name>)
   ```
2. **If found:** Use existing `company_id`
3. **If not found:**
   - Extract domain from `company_url` in signal data (strip path, get base domain)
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
   **Wait at least 30 seconds** for the scraper to complete. Large companies may take longer (up to 10-20 minutes).

3. **Check for new jobs:**
   ```
   get_company_jobs(company_id=<company_id>)
   ```
   Compare against the existing jobs from step 1.

4. **Calculate new jobs:**
   ```
   new_jobs = current_jobs - existing_jobs  (compare by URL or title)
   ```

5. **If zero new jobs:** Skip this company — do not promote the signal.

**Note:** Do NOT use manual extraction via WebFetch. The scraper handles all job extraction automatically including ATS APIs, JavaScript rendering, and LLM extraction.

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

### Step 6: REPORT

Output a summary table:

```
## Hiring Signal Results

Source: builtin_nyc

| Metric | Count |
|--------|-------|
| Signals scraped | 100 |
| Signals saved to pending | 85 |
| Duplicates skipped | 15 |
| Companies resolved | 70 |
| Companies created (Apollo) | 10 |
| Companies with new jobs | 30 |
| Skipped (no new jobs) | 40 |
| Signals unresolved | 15 |
| Total new jobs discovered | 95 |
```

If there are unresolved signals:
```
### Unresolved Signals
- "Mystery Corp is hiring" — company not found, needs manual linking
```

## Available Hiring Sources

| Source ID | Method | Notes |
|-----------|--------|-------|
| `builtin_nyc` | Playwright (10 pages) | Same parser for all BuiltIn regionals |
| `builtin_sf` | Playwright (10 pages) | |
| `builtin_boston` | Playwright (10 pages) | |
| `builtin_chicago` | Playwright (10 pages) | |
| `builtin_la` | Playwright (10 pages) | |
| `builtin_austin` | Playwright (10 pages) | |
| `builtin_seattle` | Playwright (10 pages) | |
| `builtin_colorado` | Playwright (10 pages) | |
| `startups_gallery_jobs` | Playwright | JS-rendered, Load More pagination |
| `venturefizz` | HTTP (WP REST API) | All featured jobs, 10 pages max |
| `welcometothejungle` | HTTP (Algolia API) | Groups by (company, published_at) |

## Source Code

- Scraper framework: `scripts/signal_sources/__init__.py`
- Source modules: `scripts/signal_sources/<source>.py`
- CLI: `scripts/scrape_signals.py`

## Error Handling

| Error | Action | Continue? |
|-------|--------|-----------|
| Script fails (exit 1) | Check error output, fix and re-run | No |
| 0 signals extracted | Log warning, report 0 found | Yes |
| Company resolution fails | Leave signal unresolved | Yes |
| `discover_jobs` timeout | Log warning, skip company | Yes |

## Job Comparison Logic

To determine NEW jobs only:

1. Get existing jobs before discovery: `existing = set(job["url"] for job in get_company_jobs())`
2. After discovery: `current = set(job["url"] for job in get_company_jobs())`
3. New jobs: `new = current - existing`
4. If `len(new) == 0`: skip company, do not create signal
5. If `len(new) > 0`: include in signal data with job details
