# Local Scrapers

Scrapers that run locally (on your machine) rather than on the cloud infrastructure. These are used when:
- Target sites have bot detection that blocks cloud IPs
- You need to use a residential IP address
- Testing/development of new scrapers

Results are uploaded to production via webhook endpoints.

## BuiltIn Signal Scraper

Scrapes BuiltIn (builtinnyc.com, builtinsf.com, etc.) for funding announcements and company hiring signals.

### What It Extracts

**From articles pages:**
- Funding-related article titles and URLs
- Publication dates

**From individual article pages:**
- Company name
- Company website URL
- Company BuiltIn profile URL
- Funding amount, round, valuation
- Lead investor
- Total funding to date

**From company profile pages:**
- Employee count
- Year founded
- Location (HQ)
- Industries/tags
- Tech stack
- Open positions by department

### Output Format

Each signal is a dictionary ready for webhook upload:

```python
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
        "valuation": "1.95B",
        "lead_investor": "ICONIQ",
        "total_funding": "338M",
        "employee_count": 70,
        "year_founded": 2021,
        "location": "New York, NY",
        "industries": ["Blockchain", "Fintech", "Payments", "Web3"],
        "tech_stack": ["PostgreSQL", "Redis", "TypeScript", "Solidity"],
        "open_positions": 38,
        "jobs_by_department": {
            "Engineering": 7,
            "Customer Success": 9,
            "Sales": 2
        }
    }
}
```

### Usage

**As a Python module:**

```python
from local.signals import BuiltInSignalScraper

scraper = BuiltInSignalScraper(region="nyc")
signals = await scraper.scrape(days=7)

print(f"Found {len(signals)} signals")
for signal in signals:
    print(f"- {signal['company_name']}: {signal['data'].get('amount', 'N/A')}")
```

**From command line:**

```bash
cd services/scraper

# Basic usage - NYC, last 7 days, 5 article pages
python -m local.signals.builtin_scraper

# Custom options
python -m local.signals.builtin_scraper --region sf --days 14 --pages 10

# Save to file
python -m local.signals.builtin_scraper --output signals.json

# Run with visible browser (for debugging)
python -m local.signals.builtin_scraper --no-headless
```

### Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `--region` | `nyc` | BuiltIn region: nyc, sf, chicago, boston, la, austin, seattle, colorado |
| `--days` | `7` | Only include articles from the last N days |
| `--pages` | `5` | Number of article pages to scrape |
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
0 7 * * * cd /path/to/melting/services/scraper && /path/to/venv/bin/python -m local.signals.builtin_scraper --output /tmp/builtin_signals.json >> /tmp/builtin_scraper.log 2>&1
```

### File Structure

```
local/signals/
├── __init__.py                    # Package exports
├── models.py                      # Data classes (Signal, ArticleInfo, etc.)
├── utils.py                       # Domain extraction, date parsing
├── builtin_scraper.py             # BuiltInSignalScraper class
└── startups_gallery_scraper.py    # StartupsGallerySignalScraper class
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
python -m local.signals.startups_gallery_scraper

# Scrape only funding signals
python -m local.signals.startups_gallery_scraper --type funding

# Scrape only hiring signals
python -m local.signals.startups_gallery_scraper --type hiring

# Custom options
python -m local.signals.startups_gallery_scraper --type all --days 14 --pages 5

# Save to file
python -m local.signals.startups_gallery_scraper --output signals.json

# Run with visible browser (for debugging)
python -m local.signals.startups_gallery_scraper --no-headless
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
