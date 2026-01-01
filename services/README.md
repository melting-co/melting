# Melting Microservices

This directory contains standalone microservices that run separately from the main Cloud Run application.

## Why Microservices?

Some functionality cannot run in Cloud Run's gVisor sandbox environment. Playwright/Chromium browser automation is one such case - it requires system-level access that gVisor restricts. These services run on dedicated GCE VMs where full Linux capabilities are available.

---

## Services

### `scraper/` - Job Discovery Service

A smart job discovery service with API-first routing. Uses ATS APIs (Greenhouse, Lever, Ashby, Dover, YC) when available, falls back to Playwright/Chromium for custom career pages. ATS clients extract rich metadata (salary, remote policy, benefits, etc.) for job enrichment.

**Runs on:** GCE VM (`scraper-service` in `us-central1-a`, `e2-standard-4`)
**Internal IP:** `10.128.0.2:8080`
**Auth:** Bearer token (`SCRAPER_AUTH_TOKEN`)
**GCP Console:** [Manage VM](https://console.cloud.google.com/compute/instances?project=melting-479219)

#### Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Basic health check (public) |
| `/health/status` | GET | System status with browser/queue stats (public) |
| `/health/browser` | GET | Deep health check - launches browser (public) |
| `/test-browser` | POST | Test browser launch and navigation |
| `/scrape/gallery` | POST | Scrape startups.gallery for new companies (local only - see below) |
| `/queue/career` | POST | Queue a career scrape job (async, returns job_id) |
| `/queue/stats` | GET | Get job queue statistics |
| `/queue/job/{job_id}` | GET | Get status of a specific job |

**Smart Routing:** When `/queue/career` is called, the service:
1. Detects if the career page URL is a known job board (Greenhouse, Lever, Ashby, Dover, YC)
2. Uses ATS API or HTTP scraping if available (fast, no browser needed)
3. Falls back to Playwright + LLM extraction for custom career pages
4. Handles ATS redirects gracefully (e.g., Greenhouse → custom page)
5. For slug-based discovery, uses domain verification to resolve collisions (prefers verified matches)
6. Extracts rich metadata (salary, remote policy, equity, visa sponsorship, benefits) for job enrichment

#### Browser Concurrency

The service limits concurrent browser instances to prevent OOM errors:
- **Max concurrent browsers:** 4 (configurable in `scrapers/playwright/browser_pool.py`)
- Only used for custom career pages (ATS APIs don't need browsers)
- Requests queue automatically when limit is reached
- Monitor via `/health/status`:
  ```json
  {
    "status": "ok",
    "browser_concurrency": {
      "active": 1,
      "queued": 0,
      "max": 4,
      "available": 3
    }
  }
  ```

#### Job Queue (On-Demand Scraping)

The scraper maintains a persistent SQLite job queue for async processing:

**Flow:**
1. Main app calls `POST /queue/career` with company details + webhook URL
2. Job is enqueued (returns immediately with `job_id`)
3. Background worker picks up job, routes to API or Playwright
4. On completion, sends HMAC-signed webhook to main app
5. Main app receives results via `/api/webhooks/scraper/job-complete`
6. SSE notifies frontend in real-time

**Queue Features:**
- SQLite with WAL mode for concurrent access
- Duplicate prevention per company (won't queue if pending/processing job exists)
- Automatic retry with exponential backoff (max 3 retries)
- Stale job recovery on restart (jobs stuck >5 min reset to pending)
- Persisted to `/app/data/jobs.db` (mounted volume)

**Monitor via `/queue/stats`:**
```json
{
  "queue_stats": {
    "pending": 0,
    "processing": 1,
    "completed": 15,
    "failed": 2
  },
  "browser_concurrency": {
    "active": 1,
    "queued": 0,
    "max": 2,
    "available": 1
  }
}
```

**Environment Variables:**
```bash
WEBHOOK_SECRET=...          # HMAC secret for signing webhook payloads
JOB_QUEUE_DB_PATH=/app/data/jobs.db  # Path to SQLite database (must be on persistent volume)
```

#### Deployment

```bash
cd services/scraper

# Set required environment variable
export OPENAI_API_KEY=sk-...

# Deploy (builds via Cloud Build, deploys to GCE VM)
./deploy.sh
```

#### Local Development

**Quick start with `run_local.sh`:**
```bash
cd services/scraper

# One-time setup
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env  # Edit with your OPENAI_API_KEY

# Run the service
./run_local.sh                  # Runs on port 8001 (default)
./run_local.sh --debug-logs     # With debug logging
./run_local.sh --port 8002      # Custom port
```

**Manual setup:**
```bash
cd services/scraper
pip install -r requirements.txt
playwright install chromium

ENVIRONMENT=development \
SCRAPER_AUTH_TOKEN=dev-token \
OPENAI_API_KEY=sk-... \
uvicorn main:app --reload --port 8001
```

#### Startups.Gallery Scraper (Local Workaround)

**Problem:** The startups.gallery scraper works locally but fails on GCE due to bot detection. The jobs page never loads - JavaScript executes but dynamic content doesn't render.

**Solution:** Run the scraper locally using your residential IP, then post results to the production webhook.

**Setup:**
```bash
cd services/scraper
cp .env.example .env

# Add these to .env:
PRODUCTION_URL=https://melting-v5jduzv3sa-uc.a.run.app
SCRAPER_WEBHOOK_SECRET=<same secret as production>
```

**Usage:**
```bash
cd services/scraper
source venv/bin/activate

# Scrape last 7 days (default)
python local_gallery_scraper.py

# Scrape last 14 days
python local_gallery_scraper.py 14
```

**What it does:**
1. Runs the startups.gallery scraper locally (uses your residential IP)
2. Extracts companies from funding news + job postings
3. Posts results to `POST /api/webhooks/scraper/gallery-results`
4. Main app processes items in the background (enrichment, job scraping)
5. Results appear in the Intelligence page

**Automating with cron (macOS):**
```bash
crontab -e

# Run daily at 6 AM:
0 6 * * * cd /path/to/melting/services/scraper && /path/to/venv/bin/python local_gallery_scraper.py 7 >> /tmp/gallery_scraper.log 2>&1
```

**Note:** The scheduled job for startups.gallery was removed from production (`tasks/scheduler.py`) since it must run locally. Other scheduled jobs (career scraping, inbox monitoring) still run on Cloud Run.

---

## Running Main App + Microservice Locally

To run the full stack locally (main app + scraper microservice), you need two terminals with matching configuration.

### Step 1: Configure Environment Variables

Both services need matching auth tokens and webhook secrets:

**Main app `.env` (project root):**
```bash
# Point to local scraper instead of production VM
SCRAPER_SERVICE_URL=http://localhost:8001
SCRAPER_AUTH_TOKEN=dev-token
SCRAPER_WEBHOOK_SECRET=dev-webhook-secret

# Webhook callback URL (defaults to localhost:8000 in development)
# MAIN_APP_URL=http://localhost:8000  # Optional, this is the default
```

**Scraper service `.env` (services/scraper/):**
```bash
ENVIRONMENT=development
SCRAPER_AUTH_TOKEN=dev-token           # Must match main app
WEBHOOK_SECRET=dev-webhook-secret      # Must match SCRAPER_WEBHOOK_SECRET
OPENAI_API_KEY=sk-your-key-here
JOB_QUEUE_DB_PATH=./jobs.db
PORT=8001
```

### Step 2: Start Both Services

**Terminal 1 - Scraper microservice:**
```bash
cd services/scraper
./run_local.sh
# Runs on http://localhost:8001
```

**Terminal 2 - Main app:**
```bash
./scripts/run_dev_server.sh
# Runs on http://localhost:8000
```

### Step 3: Verify Integration

1. Check scraper is running: `curl http://localhost:8001/health/status`
2. Open the app at `http://localhost:5173` (Vite frontend)
3. Navigate to a company and click "Refresh Jobs"
4. Watch Terminal 1 for scraper logs, Terminal 2 for main app logs

### How It Works

```
┌─────────────────────────────────────────────────────────────────────┐
│ Browser (localhost:5173)                                            │
│   └── Click "Refresh Jobs"                                          │
│           ↓                                                         │
├─────────────────────────────────────────────────────────────────────┤
│ Main App (localhost:8000)                                           │
│   └── POST /api/companies/{id}/jobs/refresh                         │
│           ↓ scraper_client.queue_career_scrape()                    │
│           ↓                                                         │
├─────────────────────────────────────────────────────────────────────┤
│ Scraper Service (localhost:8001)                                    │
│   └── POST /queue/career → Returns job_id immediately               │
│           ↓ Background worker processes job                         │
│           ↓ Uses ATS API or Playwright                              │
│           ↓                                                         │
│   └── POST localhost:8000/api/webhooks/scraper/job-complete         │
│           ↓ (HMAC-signed webhook)                                   │
├─────────────────────────────────────────────────────────────────────┤
│ Main App (localhost:8000)                                           │
│   └── Receives webhook, updates database                            │
│   └── Publishes SSE event                                           │
│           ↓                                                         │
├─────────────────────────────────────────────────────────────────────┤
│ Browser (localhost:5173)                                            │
│   └── SSE subscription receives "jobs_updated" event                │
│   └── UI refreshes to show new jobs                                 │
└─────────────────────────────────────────────────────────────────────┘
```

### Troubleshooting Local Development

**"Scraper service not configured" error:**
- Ensure `SCRAPER_SERVICE_URL` and `SCRAPER_AUTH_TOKEN` are set in main app `.env`
- Verify scraper is running: `curl http://localhost:8001/health`

**"Webhook signature verification failed" error:**
- Ensure `WEBHOOK_SECRET` in scraper `.env` matches `SCRAPER_WEBHOOK_SECRET` in main app `.env`

**Jobs not appearing after scrape:**
- Check scraper logs for errors
- Verify webhook callback URL: main app should log "Received scraper webhook"
- Check main app logs for database errors

**Browser timeout in scraper:**
- Ensure Playwright chromium is installed: `playwright install chromium`
- Check system resources (browser needs ~500MB RAM)

#### Architecture

```
services/scraper/
├── main.py                    # FastAPI application setup
├── api/
│   ├── models.py              # Pydantic request/response models
│   └── routes/                # FastAPI endpoints
│       ├── health.py          # Health check endpoints
│       ├── queue.py           # Job queue endpoints + SSRF validation
│       └── scraping.py        # Direct scraping endpoints
├── connectors/                # ATS API clients (extract jobs + metadata)
│   ├── greenhouse_client.py   # Greenhouse API + redirect detection
│   ├── lever_client.py        # Lever API + redirect detection
│   ├── ashby_client.py        # Ashby API + metadata (salary, remote, benefits)
│   ├── dover_client.py        # Dover API + metadata (salary, equity, visa)
│   └── yc_client.py           # YC job board + metadata (salary, experience, skills)
├── core/
│   ├── infrastructure/        # Config, logging, health, rate limiting
│   │   ├── config.py
│   │   ├── exceptions.py
│   │   ├── health.py
│   │   ├── logging.py
│   │   └── rate_limiter.py
│   ├── job_fetching/          # Job fetching logic
│   │   ├── job_board_router.py  # Detects job board type from URL
│   │   └── job_fetcher.py       # fetch_company_jobs() + fetch_job_content()
│   ├── queue/                 # Job queue + background worker
│   │   ├── job_queue.py       # SQLite job queue with WAL mode
│   │   └── worker.py          # Async worker, webhook delivery
│   └── models.py              # Shared domain models (JobType, JobStatus)
├── scrapers/
│   ├── playwright/            # Browser automation infrastructure
│   │   ├── browser_pool.py    # Browser pool (semaphore + lifecycle)
│   │   ├── playwright_browser.py  # Low-level browser management
│   │   └── page_extractor.py  # Content extraction helpers
│   ├── career_page/           # Career page scraper (Playwright + LLM)
│   ├── company_news/          # News/blog discovery (RSS, sitemap, crawling)
│   └── startups_gallery/      # startups.gallery scraper
├── deploy.sh                  # Deployment script
├── run_local.sh               # Local development runner
├── setup-gce.sh               # GCE VM setup script
├── Dockerfile                 # Container image
└── requirements.txt           # Python dependencies
```

---

## Integration with Main App

The main Cloud Run application communicates with the scraper via HTTP:

```python
# src/melting/connectors/scraper_client.py
from melting.connectors.scraper_client import scraper_client

# Queue a career scrape (async, returns immediately)
result = await scraper_client.queue_career_scrape(
    company_id="uuid",
    domain="stripe.com",
    company_name="Stripe",
    career_page_url="https://stripe.com/jobs"  # optional
)
# Returns: {"job_id": "...", "status": "queued", "is_duplicate": False}
# Results delivered via webhook when complete

# Scrape startups.gallery (sync)
items = await scraper_client.scrape_gallery(cutoff_time)
```

**Webhook Callback:** When a queued job completes, the scraper POSTs to `/api/webhooks/scraper/job-complete` with:
- `job_id`, `company_id`, `status` ("completed" or "failed")
- `jobs` (list of discovered jobs), `career_page_url`, `ats_type`

**Environment Variables (main app):**
```
SCRAPER_SERVICE_URL=http://10.128.0.2:8080
SCRAPER_AUTH_TOKEN=dev-token
SCRAPER_WEBHOOK_SECRET=...   # Must match WEBHOOK_SECRET on scraper
MAIN_APP_URL=https://melting.live
```

---

## Monitoring

### Check Service Status

```bash
# SSH to VM
gcloud compute ssh scraper-service --zone=us-central1-a

# Inside VM
docker ps                                    # Container running?
docker logs scraper --tail 50                # Recent logs
curl http://localhost:8080/health/status     # Concurrency status
```

### View Logs

```bash
# From local machine
gcloud compute ssh scraper-service --zone=us-central1-a \
  --command="docker logs scraper --tail 100"
```

---

## Troubleshooting

### Service Not Responding

1. Check if container is running:
   ```bash
   gcloud compute ssh scraper-service --zone=us-central1-a \
     --command="docker ps"
   ```

2. Check container logs for errors:
   ```bash
   gcloud compute ssh scraper-service --zone=us-central1-a \
     --command="docker logs scraper --tail 50"
   ```

3. Restart container:
   ```bash
   gcloud compute ssh scraper-service --zone=us-central1-a \
     --command="docker restart scraper"
   ```

### Browser Timeouts

If scrapes are timing out, check browser concurrency:
```bash
curl http://10.128.0.2:8080/health/status
```

If `queued` is high, requests are waiting for browser slots. Consider:
- Increasing `MAX_CONCURRENT_BROWSERS` (requires more VM memory)
- Upgrading VM size (current: e2-standard-4 with 16GB RAM)

### OOM Errors

Each browser instance uses ~500MB RAM. With 16GB total and 4 concurrent browsers:
- ~2GB for browsers
- ~14GB for system + container overhead

Current setup has plenty of headroom. If seeing OOM, check for memory leaks.
