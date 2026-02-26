# Local Scrapers

> **Note:** For the main workflow documentation, see the Claude skill at `.claude/skills/signals/SKILL.md`.
> Use `/signals` in Claude Code to invoke the skill.

Scrapers that run locally (on your machine) rather than on the cloud infrastructure. These are used when:
- Target sites have bot detection that blocks cloud IPs
- You need to use a residential IP address
- Testing/development of new scrapers

Results are uploaded to production via webhook endpoints.

## BuiltIn Signal Scraper

Scrapes BuiltIn (builtinnyc.com, builtinsf.com, etc.) for funding announcements and company hiring signals.

### Signal Types

**Funding signals** (`--type funding`):
- Scraped from articles pages (e.g., `/articles`)
- Includes funding amount, round, valuation, lead investor
- Enriched with company profile data (employee count, tech stack, etc.)

**Hiring signals** (`--type hiring`):
- Scraped from jobs pages (e.g., `/jobs`)
- Groups jobs by company
- Fast - does not visit individual company profiles
- Signals without domains stay unlinked; users can link via "Find company" in UI

### Output Format

**Funding Signal:**

```json
{
    "company_name": "Rain",
    "company_domain": "rain.xyz",
    "category": "company_funding",
    "signal_type": "funding",
    "source": "builtin_nyc",
    "source_url": "https://www.builtinnyc.com/articles/rain-raises-250m...",
    "title": "Rain Secures $250M to Build Stablecoin Payments Infrastructure",
    "signal_date": "2026-01-12",
    "data": {
        "amount": "250M",
        "round": "Series C",
        "lead_investor": "ICONIQ",
        "employee_count": 70,
        "year_founded": 2021,
        "industries": ["Blockchain", "Fintech", "Payments"],
        "tech_stack": ["PostgreSQL", "Redis", "TypeScript"]
    }
}
```

**Hiring Signal:**

```json
{
    "company_name": "Mastercard",
    "company_domain": "",
    "category": "company_hiring",
    "signal_type": "hiring",
    "source": "builtin_nyc",
    "source_url": "https://www.builtinnyc.com/company/mastercard",
    "title": "Mastercard is hiring: 3 new positions",
    "signal_date": "2026-01-17",
    "data": {
        "new_jobs_count": 3,
        "job_titles": [
            "Manager, Finance Business Partner",
            "Principal Software Engineer",
            "Vice President, Finance Business Partner"
        ],
        "builtin_company_url": "https://www.builtinnyc.com/company/mastercard",
        "jobs_by_work_type": {
            "Hybrid": 3
        }
    }
}
```

Note: Hiring signals have `company_domain: ""` - users can link via "Find company" in UI.

### Usage

**From command line:**

```bash
cd services/scraper

# Scrape funding signals (default)
python -m local.signals.source_scrapers.builtin_scraper --type funding

# Scrape hiring signals (fast - no profile visits)
python -m local.signals.source_scrapers.builtin_scraper --type hiring

# Scrape both funding and hiring
python -m local.signals.source_scrapers.builtin_scraper --type all

# Custom options
python -m local.signals.source_scrapers.builtin_scraper --type hiring --region sf --pages 3

# Save to file
python -m local.signals.source_scrapers.builtin_scraper --type hiring --output hiring_signals.json

# Run with visible browser (for debugging)
python -m local.signals.source_scrapers.builtin_scraper --no-headless
```

**As a Python module:**

```python
from local.signals import BuiltInSignalScraper

scraper = BuiltInSignalScraper(region="nyc")

# Funding signals
funding_signals = await scraper.scrape(days=7)

# Hiring signals
hiring_signals = await scraper.scrape_hiring(max_jobs_pages=5, min_jobs_per_company=1)

print(f"Found {len(funding_signals)} funding, {len(hiring_signals)} hiring signals")
```

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `--type` | `funding` | Signal type: `funding`, `hiring`, or `all` |
| `--region` | `nyc` | BuiltIn region: nyc, sf, chicago, boston, la, austin, seattle, colorado |
| `--days` | `7` | Only include articles from the last N days (funding only) |
| `--pages` | `5` | Number of pages to scrape |
| `--min-jobs` | `1` | Minimum jobs per company for hiring signals |
| `--output` | stdout | Output JSON file path |
| `--no-headless` | false | Run browser in visible mode |

### Supported Regions

| Region | URL |
|--------|-----|
| nyc | builtinnyc.com |
| sf | builtinsf.com |
| chicago | builtinchicago.org |
| boston | builtinboston.com |
| la | builtinla.com |
| austin | builtinaustin.com |
| seattle | builtinseattle.com |
| colorado | builtincolorado.com |

### Rate Limiting

The scraper includes built-in rate limiting:
- 1.5 second delay between page requests
- Configurable via `request_delay` parameter in constructor

### Requirements

- Python 3.10+
- Playwright (`pip install playwright && playwright install chromium`)

### Uploading to Production

To upload signals to the production webhook:

```python
import httpx
from local.signals import BuiltInSignalScraper

# Scrape signals
scraper = BuiltInSignalScraper(region="nyc")
signals = await scraper.scrape(days=7)

# Upload to production
async with httpx.AsyncClient(timeout=60.0) as client:
    response = await client.post(
        "https://your-production-url/api/webhooks/signals",
        json={"signals": signals},
        headers={"Authorization": f"Bearer {WEBHOOK_SECRET}"},
    )
    print(f"Uploaded {len(signals)} signals: {response.status_code}")
```

### Scheduling with Cron

To run daily at 7 AM:

```bash
crontab -e

# Add this line:
0 7 * * * cd /path/to/melting/services/scraper && /path/to/venv/bin/python -m local.signals.source_scrapers.builtin_scraper --output /tmp/builtin_signals.json >> /tmp/builtin_scraper.log 2>&1
```

### File Structure

```
local/signals/
├── __init__.py                    # Package exports
├── daily_workflow.py              # Main CLI orchestrator (use this)
├── pipeline.py                    # Legacy CLI (still works)
├── upload.py                      # Webhook uploader with retry logic
├── local_resolver.py              # Company resolution (cache + Apollo)
├── local_storage.py               # Signal batch storage
├── company_cache.py               # Local company cache
├── deduplication.py               # Historical + cross-source deduplication
├── state_manager.py               # Seen URL tracking
├── apollo_client.py               # Apollo API client (full enrichment data)
├── cache/                         # Company cache (gitignored)
├── storage/                       # Signal batches (gitignored)
├── state/                         # State files (gitignored)
├── output/                        # Legacy output (gitignored)
├── docs/                          # Documentation
└── source_scrapers/               # Individual scraper implementations
    ├── __init__.py                # Scraper exports
    ├── models.py                  # Data classes (Signal, ArticleInfo, etc.)
    ├── utils.py                   # Domain extraction, date parsing
    ├── a16z_scraper.py            # A16ZSignalScraper (portfolio jobs)
    ├── builtin_scraper.py         # BuiltInSignalScraper (regional)
    ├── startups_gallery_scraper.py # StartupsGallerySignalScraper
    ├── techcrunch_scraper.py      # TechCrunchSignalScraper (RSS-based)
    ├── venturefizz_scraper.py     # VentureFizzSignalScraper (Boston/NE)
    ├── welcome_to_the_jungle_scraper.py # WelcomeToTheJungleSignalScraper (EU)
    ├── wellfound_scraper.py       # WellfoundSignalScraper (disabled)
    └── yc_scraper.py              # YCombinatorSignalScraper (YC jobs)
```

---

## Pipeline CLI

The pipeline orchestrates scraping, uploading, and processing signals.

### Usage

```bash
cd services/scraper

# Full pipeline: scrape all sources → upload → trigger processing
python -m local.signals.pipeline --process

# Just scrape and save locally (no upload)
python -m local.signals.pipeline --scrape-only

# Scrape specific source only
python -m local.signals.pipeline --source techcrunch --scrape-only

# Upload previously scraped signals
python -m local.signals.pipeline --upload-only

# Trigger processing of already-uploaded signals
python -m local.signals.pipeline --process-only

# Preview what would be uploaded (no actual upload)
python -m local.signals.pipeline --dry-run

# List available sources
python -m local.signals.pipeline --list-sources
```

### Pipeline Options

| Option | Description |
|--------|-------------|
| `--scrape-only` | Only scrape, save to output/ |
| `--upload-only` | Upload previously scraped signals |
| `--process-only` | Trigger processing of uploaded signals |
| `--process` | Full pipeline with processing at end |
| `--source X` | Scrape specific source (can repeat) |
| `--days N` | Look back N days (default: 7) |
| `--dry-run` | Preview without uploading |
| `--no-headless` | Run browsers visibly |
| `--input FILE` | Input file for upload-only mode |

### Environment Variables

```bash
PRODUCTION_URL=https://melting.live
SCRAPER_WEBHOOK_SECRET=your_secret_here
```

---

## Startups Gallery Signal Scraper

Scrapes [startups.gallery](https://startups.gallery) for funding announcements and company hiring signals.

### What It Extracts

**From the news page (`/news`):**
- Company name and profile URL
- Funding amount and round (e.g., "$350M Series D")
- Funding date
- Lead investor
- **Source URL** - Direct link to original article (Reuters, TechCrunch, finsmes, etc.)

**From the jobs page (`/jobs`):**
- Companies with active job postings
- Job count per company
- Job titles and locations
- Direct links to job postings (Ashby, Greenhouse, Lever, etc.)

**From company profile pages:**
- Company website domain (via "Visit Website" link)

### Output Format

**Funding Signal:**

```json
{
    "company_name": "Higgsfield",
    "company_domain": "higgsfield.ai",
    "category": "company_funding",
    "signal_type": "funding",
    "source": "startups_gallery",
    "source_url": "https://www.reuters.com/business/media-telecom/ai-video-startup-higgsfield...",
    "title": "Higgsfield raises $80M Series A",
    "signal_date": "2026-01-15",
    "data": {
        "amount": "80M",
        "round": "Series A",
        "lead_investor": "Accel",
        "startups_gallery_url": "https://startups.gallery/companies/higgsfield"
    }
}
```

**Hiring Signal:**

```json
{
    "company_name": "Vibe",
    "company_domain": "vibe.co",
    "category": "company_hiring",
    "signal_type": "hiring",
    "source": "startups_gallery",
    "source_url": "https://startups.gallery/jobs",
    "title": "Vibe is hiring (3 open positions)",
    "signal_date": "2026-01-17",
    "data": {
        "job_count": 3,
        "job_titles": [
            "Senior Software Engineer - Data Platform",
            "Senior Product Manager - Performance",
            "Junior/Mid Backend Engineer - Performance"
        ],
        "locations": ["Paris, France"],
        "sample_job_urls": [
            "https://jobs.ashbyhq.com/vibe/6f443346-8ae0-409d-9251-5da21a977a08"
        ],
        "startups_gallery_url": "https://startups.gallery/companies/vibe"
    }
}
```

### Usage

**As a Python module:**

```python
from local.signals import StartupsGallerySignalScraper

scraper = StartupsGallerySignalScraper()

# Scrape both funding and hiring signals
signals = await scraper.scrape(days=7, signal_type="all")

# Scrape only funding signals
funding_signals = await scraper.scrape(days=7, signal_type="funding")

# Scrape only hiring signals
hiring_signals = await scraper.scrape(days=7, signal_type="hiring")

print(f"Found {len(signals)} signals")
```

**From command line:**

```bash
cd services/scraper

# Scrape both funding and hiring signals (default)
python -m local.signals.source_scrapers.startups_gallery_scraper

# Scrape only funding signals
python -m local.signals.source_scrapers.startups_gallery_scraper --type funding

# Scrape only hiring signals
python -m local.signals.source_scrapers.startups_gallery_scraper --type hiring

# Custom options
python -m local.signals.source_scrapers.startups_gallery_scraper --type all --days 14 --pages 5

# Save to file
python -m local.signals.source_scrapers.startups_gallery_scraper --output signals.json

# Run with visible browser (for debugging)
python -m local.signals.source_scrapers.startups_gallery_scraper --no-headless
```

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `--type` | `all` | Signal type: `funding`, `hiring`, or `all` |
| `--days` | `7` | Only include signals from the last N days |
| `--pages` | `3` | Number of "Load More" clicks to perform |
| `--output` | stdout | Output JSON file path |
| `--no-headless` | false | Run browser in visible mode |

### Key Features

- **Source URLs for Funding**: Unlike other scrapers, this extracts the original article URL (Reuters, TechCrunch, etc.) not just the startups.gallery reference
- **Grouped Hiring Data**: Jobs are grouped by company with counts, titles, and locations
- **Automatic Domain Resolution**: Visits company profiles to extract website domains

### Rate Limiting

The scraper includes built-in rate limiting:
- 1.5 second delay between page requests
- Configurable via `request_delay` parameter in constructor

### Technical Notes

- Site is Framer-based with client-side JavaScript rendering
- Uses `wait_until='networkidle'` plus extra waits for content to render
- Job listings link to various ATS platforms (Ashby, Greenhouse, Lever, Dover, Workable)

---

## TechCrunch Signal Scraper

Scrapes [TechCrunch Fundraising](https://techcrunch.com/category/fundraising/) for funding announcements.

### How It Works

Unlike other scrapers, this one uses **RSS + httpx** instead of Playwright:
1. Fetches RSS feed from `https://techcrunch.com/category/fundraising/feed/` (~20 articles)
2. Filters articles by funding keywords (raises, secures, Series A, etc.)
3. Excludes noise articles (predictions, tips, roundups)
4. Extracts funding details (amount, round, company name) via regex from title/description
5. Visits article pages with httpx to find company website links
6. Returns structured signals

### Output Format

```json
{
    "company_name": "Deepgram",
    "company_domain": "deepgram.com",
    "category": "company_funding",
    "signal_type": "funding",
    "source": "techcrunch",
    "source_url": "https://techcrunch.com/2026/01/13/deepgram-raises-130m...",
    "title": "Deepgram raises $130M at $1.3B valuation",
    "signal_date": "2026-01-13",
    "data": {
        "amount": "130M",
        "round": "Series B",
        "lead_investor": "Accel",
        "author": "Connie Loizos"
    }
}
```

Note: If no company domain is found in the article, `company_domain` will be empty - users can link via "Find company" in UI.

### Usage

**As a Python module:**

```python
from local.signals import TechCrunchSignalScraper

scraper = TechCrunchSignalScraper()

# Scrape funding signals from the last 7 days
signals = await scraper.scrape(days=7)

print(f"Found {len(signals)} signals")
```

**From command line:**

```bash
cd services/scraper

# Scrape funding signals (default: last 7 days)
python -m local.signals.source_scrapers.techcrunch_scraper

# Custom options
python -m local.signals.source_scrapers.techcrunch_scraper --days 14

# Save to file
python -m local.signals.source_scrapers.techcrunch_scraper --output techcrunch_signals.json
```

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `--days` | `7` | Only include articles from the last N days |
| `--output` | stdout | Output JSON file path |

### Key Features

- **No browser needed**: Uses RSS feed only (fast, lightweight)
- **Smart filtering**: Excludes VC predictions, tips articles, and roundups
- **Regex-based extraction**: Extracts amount, round type, company name, and lead investor
- **Manual linking**: Signals without domains stay unlinked; users can link via "Find company" in UI

### Requirements

- Python 3.10+
- httpx (`pip install httpx`)

---

## VentureFizz Signal Scraper

Scrapes [VentureFizz Jobs](https://venturefizz.com/jobs/) for hiring signals from Boston/Northeast tech companies.

### How It Works

The scraper uses a **two-phase extraction** approach:

1. **Phase 1 - Listing Pages**: Scrapes job URLs, titles, and functions from the jobs listing pages
2. **Phase 2 - Detail Pages**: Fetches each job detail page to extract company name (5 concurrent tabs)

This approach is necessary because VentureFizz removed company links from the job listing cards (Feb 2026). Company names are now only available on job detail pages.

### What It Extracts

**From job listing pages (`/jobs`):**
- Job titles and URLs
- Job functions (e.g., "Software Engineering & QA", "Marketing")

**From job detail pages (`/job/{slug}`):**
- Company name (from page title format: `"{Job Title} at {Company Name}"`)
- Company slug (from company link: `/company/{slug}/`)

### Output Format

**Hiring Signal:**

```json
{
    "company_name": "Klaviyo",
    "company_domain": "",
    "category": "company_hiring",
    "signal_type": "hiring",
    "source": "venturefizz",
    "source_url": "https://venturefizz.com/company/klaviyo/",
    "title": "Klaviyo is hiring: 5 open positions",
    "signal_date": "2026-01-17",
    "data": {
        "job_count": 5,
        "job_titles": [
            "Lead Software Engineer – Sending Platform",
            "Lead Software Engineer – Email Platforms",
            "Brand Marketing Senior Lead",
            "Senior Product Manager"
        ],
        "venturefizz_company_url": "https://venturefizz.com/company/klaviyo/",
        "job_functions": ["Software Engineering & QA", "Marketing", "Product Management"]
    }
}
```

Note: `company_domain` is left empty - users can link via "Find company" in UI.

### Usage

**As a Python module:**

```python
from local.signals import VentureFizzSignalScraper

scraper = VentureFizzSignalScraper()

# Scrape hiring signals (3 pages by default, 50 jobs per page)
signals = await scraper.scrape()

# Scrape more pages
signals = await scraper.scrape(pages=5)

# Filter to companies with multiple openings
signals = await scraper.scrape(pages=3, min_jobs_per_company=2)

print(f"Found {len(signals)} signals")
```

**From command line:**

```bash
cd services/scraper

# Scrape hiring signals (default: 3 pages)
python -m local.signals.source_scrapers.venturefizz_scraper

# Scrape more pages
python -m local.signals.source_scrapers.venturefizz_scraper --pages 5

# Filter to companies with 2+ jobs
python -m local.signals.source_scrapers.venturefizz_scraper --min-jobs 2

# Save to file
python -m local.signals.source_scrapers.venturefizz_scraper --output venturefizz_signals.json

# Run with visible browser (for debugging)
python -m local.signals.source_scrapers.venturefizz_scraper --no-headless
```

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `--pages` | `3` | Number of pages to scrape (50 jobs per page) |
| `--min-jobs` | `1` | Minimum jobs per company for hiring signals |
| `--output` | stdout | Output JSON file path |
| `--no-headless` | false | Run browser in visible mode |

### Key Features

- **Boston/Northeast Focus**: VentureFizz specializes in the Boston and Northeast tech ecosystem
- **Two-Phase Extraction**: Fetches company names from job detail pages for accuracy
- **Concurrent Fetching**: Uses 5 browser tabs in parallel for speed (~30s for 150 jobs)
- **Job Grouping**: Groups multiple jobs by company into single signals
- **Job Function Categorization**: Captures job functions (Engineering, Sales, Marketing, etc.)

### Performance

- **Phase 1**: ~3 seconds per listing page (50 jobs)
- **Phase 2**: ~30 seconds for 150 job detail pages (5 concurrent tabs)
- **Total**: ~40 seconds for 3 pages (150 jobs, ~35 companies)

### Rate Limiting

The scraper includes built-in rate limiting:
- 1.5 second delay between listing page requests
- 0.3 second delay per concurrent tab for detail pages
- Configurable via `request_delay` parameter in constructor

### Limitations

- VentureFizz does not display posted dates on job listings, so date filtering is not supported
- Use `--pages` to control how much data to scrape
- Slower than scrapers that can extract company info from listing pages

### Requirements

- Python 3.10+
- Playwright (`pip install playwright && playwright install chromium`)

---

## Y Combinator Signal Scraper

Scrapes [Work at a Startup](https://www.workatastartup.com/companies) for hiring signals from YC-backed companies.

### What It Extracts

**From the companies directory (`/companies`):**
- Company name and YC batch (e.g., "W24", "S23", "F25")
- Job titles, counts, and salary ranges
- Company details: location, headcount, industry
- Company description

**State Tracking (Deduplication):**
- Tracks previously seen job titles per company
- Only emits signals for **NEW** jobs not seen before
- State stored in `services/scraper/yc_scraper_state.json`

### Output Format

**Hiring Signal (new jobs detected):**

```json
{
    "company_name": "Nextera Robotics",
    "company_domain": "",
    "category": "company_hiring",
    "signal_type": "hiring",
    "source": "yc_workatastartup",
    "source_url": "https://www.workatastartup.com/companies/nextera-robotics",
    "title": "Nextera Robotics (S20) posted 2 new positions",
    "signal_date": "2026-01-17",
    "data": {
        "new_jobs_count": 2,
        "job_titles": [
            "Machine Learning Engineer",
            "Full-Stack Engineer"
        ],
        "is_new_jobs": true,
        "yc_batch": "S20",
        "yc_company_url": "https://www.workatastartup.com/companies/nextera-robotics",
        "location": "Boston",
        "headcount": "20 people",
        "industry": "Industrials",
        "salary_ranges": ["$130K - $180K", "$115K - $150K"]
    }
}
```

Note: `company_domain` is left empty - users can link via "Find company" in UI.

### Usage

**As a Python module:**

```python
from local.signals import YCombinatorSignalScraper

scraper = YCombinatorSignalScraper()

# Scrape hiring signals (only NEW jobs, uses state tracking)
signals = await scraper.scrape()

# Scrape ALL jobs (ignore state, useful for first run)
signals = await scraper.scrape(track_state=False)

# Filter to companies with multiple openings
signals = await scraper.scrape(min_jobs_per_company=2)

print(f"Found {len(signals)} signals")
```

**From command line:**

```bash
cd services/scraper

# Scrape NEW jobs only (uses state tracking for deduplication)
python -m local.signals.source_scrapers.yc_scraper --output yc_signals.json

# First run or reset: scrape ALL jobs (no deduplication)
python -m local.signals.source_scrapers.yc_scraper --no-track-state --output yc_signals.json

# Reset state file and start fresh
python -m local.signals.source_scrapers.yc_scraper --reset-state --output yc_signals.json

# Filter to companies with 2+ jobs
python -m local.signals.source_scrapers.yc_scraper --min-jobs 2

# Control scroll depth (more scrolls = more companies)
python -m local.signals.source_scrapers.yc_scraper --max-scrolls 100

# Run with visible browser (for debugging)
python -m local.signals.source_scrapers.yc_scraper --no-headless
```

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `--min-jobs` | `1` | Minimum jobs per company for hiring signals |
| `--max-scrolls` | `200` | Maximum scroll attempts to load companies |
| `--output` | stdout | Output JSON file path |
| `--no-headless` | false | Run browser in visible mode |
| `--no-track-state` | false | Disable deduplication (emit all jobs) |
| `--reset-state` | false | Delete state file before running |

### State Tracking (Deduplication)

The scraper maintains a state file (`yc_scraper_state.json`) to track previously seen jobs:

```json
{
    "Nextera Robotics": ["Machine Learning Engineer", "Sr. Business Development Manager"],
    "VectorShift": ["Backend Engineer (India)", "Designer", "QA Engineer"]
}
```

**How it works:**
1. On each run, the scraper loads the previous state
2. For each company, it compares current jobs with previously seen jobs
3. Only emits signals for companies with NEW job titles
4. Saves the updated state after scraping

**Signal titles reflect this:**
- New jobs detected: `"Nextera Robotics (S20) posted 2 new positions"`
- All jobs (no tracking): `"Nextera Robotics (S20) is hiring: 4 open positions"`

### Key Features

- **Authenticated Access**: Logs into YC account to access full company directory (1000+ companies vs ~30 without login)
- **State Tracking**: Only emits signals for NEW jobs, preventing duplicates on daily runs
- **YC Batch Extraction**: Captures batch info (W24, S23, F25, etc.) for each company
- **Rich Company Data**: Extracts location, headcount, industry, salary ranges
- **Infinite Scroll Handling**: Automatically scrolls to load all companies

### Rate Limiting

The scraper includes built-in rate limiting:
- 1.0 second delay between scroll actions
- Automatic login with 5 second wait for redirect

### Authentication

The scraper uses hardcoded credentials to login to Work at a Startup via YC's central authentication (`account.ycombinator.com`). This enables access to the full company directory.

### Requirements

- Python 3.10+
- Playwright (`pip install playwright && playwright install chromium`)
