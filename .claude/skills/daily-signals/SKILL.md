---
name: daily-signals
description: Daily signal pipeline — scrape sources, resolve companies, discover jobs. Replaces scrape-hiring-signals and scrape-news-signals.
---

# Daily Signals Pipeline

Unified workflow for scraping signal sources, resolving companies (with Apollo enrichment), and discovering new jobs.

## Usage

```
/daily-signals
```

## Workflow

### Step 1: SCRAPE (parallel)

Start the Cloud SQL proxy once, then run all scrapers in parallel.

```bash
source venv/bin/activate
```

**Start proxy (if not already running):**
```bash
cloud-sql-proxy melting-479219:us-central1:melting-db --port=5433 &
PROXY_PID=$!
sleep 2  # wait for proxy to be ready
```

**Run all 13 sources in parallel** using `run_in_background` Bash calls — each scraper is independent:

| Group | Sources | Method |
|-------|---------|--------|
| HTTP (fast) | `venturefizz`, `welcometothejungle`, `techcrunch` | No browser needed, finish in seconds |
| Playwright | `builtin_nyc`, `builtin_sf`, `builtin_boston`, `builtin_chicago`, `builtin_la`, `builtin_austin`, `builtin_seattle`, `builtin_colorado`, `startups_gallery_jobs`, `startups_gallery_news` | Each launches its own browser |

For each source, run as a background Bash command:
```bash
python scripts/scrape_signals.py --source <SOURCE> --days 7 2>&1
```

**Why this is safe:** Each scraper creates its own browser instance and DB connection pool. The Cloud SQL proxy is shared but handles concurrent connections. The `start_cloud_sql_proxy()` in the script detects the proxy is already running and skips starting its own, so no process will kill the shared proxy.

Collect output from all 13 as they finish. Track inserted vs skipped per source.

**After all scrapers complete**, stop the proxy:
```bash
kill $PROXY_PID 2>/dev/null
```

### Step 2: RESOLVE

Run the batch resolver to match signals to companies with Apollo enrichment.

Use the user's prod user ID (check memory for `reference_prod_user_id.md`), then run:
```bash
python scripts/signal_sources/resolve_signals.py --batch-size 500 --user-id <USER_ID>
```

This will:
- Match signals to existing companies by domain/name
- Create new companies via Apollo enrichment when a domain is available
- Search Apollo for domains when only a company name is known
- Write unresolved signals to `output/unresolved_signals.json`

### Step 3: MANUAL RESOLVE

Read `output/unresolved_signals.json`. For each unresolved signal:

1. Web search for the company's domain
2. Create the company: `create_company(domain=<domain>)`
3. Resolve the signal: `resolve_pending_signal(pending_signal_id=<id>, company_id=<id>, resolution_method="manual")`

Skip signals where no company domain can be found — they'll remain in pending.

### Step 4: DISCOVER JOBS (hiring signals only)

For companies resolved from **hiring** sources (builtin_*, startups_gallery_jobs, welcometothejungle, venturefizz):

1. Get existing jobs: `get_company_jobs(company_id=<id>)`
2. Trigger discovery: `discover_jobs(company_id=<id>)`
3. Wait 30+ seconds for scraper to complete
4. Get updated jobs: `get_company_jobs(company_id=<id>)`
5. Compare to find new jobs

**Note:** Do NOT use WebFetch for job extraction. The scraper handles ATS APIs, JS rendering, and LLM extraction automatically.

### Step 5: REPORT

Output a summary:

```
## Daily Signals Report

| Metric | Count |
|--------|-------|
| Sources scraped | 13 |
| Signals inserted | X |
| Duplicates skipped | X |
| Resolved (existing company) | X |
| Resolved (Apollo created) | X |
| Manually resolved | X |
| Unresolved | X |
| Companies with new jobs | X |
| Total new jobs discovered | X |
```

If there are still-unresolved signals:
```
### Still Unresolved
- "Company Name" — no domain found
```

## Available Sources

| Source ID | Type | Method |
|-----------|------|--------|
| `builtin_nyc` | Hiring | Playwright |
| `builtin_sf` | Hiring | Playwright |
| `builtin_boston` | Hiring | Playwright |
| `builtin_chicago` | Hiring | Playwright |
| `builtin_la` | Hiring | Playwright |
| `builtin_austin` | Hiring | Playwright |
| `builtin_seattle` | Hiring | Playwright |
| `builtin_colorado` | Hiring | Playwright |
| `startups_gallery_jobs` | Hiring | Playwright |
| `venturefizz` | Hiring | HTTP (WP REST) |
| `welcometothejungle` | Hiring | HTTP (Algolia) |
| `techcrunch` | Funding | HTTP (RSS/XML) |
| `startups_gallery_news` | Funding | Playwright |

## Source Code

- Signal scrapers: `scripts/signal_sources/<source>.py`
- Scraper CLI: `scripts/scrape_signals.py`
- Resolver: `scripts/signal_sources/resolve_signals.py`

## Error Handling

| Error | Action | Continue? |
|-------|--------|-----------|
| Scrape script fails (exit 1) | Check error output, fix and re-run | No |
| 0 signals extracted | Log warning, move to next source | Yes |
| Company resolution fails | Signal stays unresolved | Yes |
| `discover_jobs` timeout | Log warning, skip company | Yes |
