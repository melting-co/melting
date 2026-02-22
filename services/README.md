# Melting Microservices

This directory contains standalone microservices that run separately from the main Cloud Run application.

## Why Microservices?

Some functionality cannot run in Cloud Run's gVisor sandbox environment. Browser automation requires system-level access that gVisor restricts. These services run on dedicated GCE VMs where full Linux capabilities are available.

---

## Services

### `scraper/` - Job Discovery Service

A smart job discovery service with API-first routing. Uses ATS APIs (Greenhouse, Lever, Ashby, Dover, YC) when available, falls back to stealth browser + LLM extraction for custom career pages.

**Browser stack:** Patchright (patched Playwright for CDP leak fixes) + browserforge (Bayesian fingerprint generation) + Xvfb (headed mode in Docker to bypass headless detection).

**Runs on:** GCE VM (`scraper-service` in `us-central1-a`)
**Internal IP:** `10.128.0.2:8080`
**Auth:** Bearer token (`SCRAPER_AUTH_TOKEN`)

#### Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Basic health check (public) |
| `/health/status` | GET | Browser pool concurrency stats (public) |
| `/health/browser` | GET | Deep check - launches Chrome (public) |
| `/health/detailed` | GET | System health + queue stats (public) |
| `/test-browser` | POST | Test browser launch and navigation |
| `/queue/career` | POST | Queue career scrape (async, returns job_id) |
| `/queue/job-detail` | POST | Queue job detail fetch (async) |
| `/queue/stats` | GET | Job queue statistics |
| `/scrape/job` | POST | Fetch single job content (synchronous) |

**Smart Routing:** When `/queue/career` is called, the service uses 4-path routing:
1. **Path 1:** Known ATS URL provided -> ATS HTTP client (no browser)
2. **Path 2:** Known non-ATS URL -> browser scraping
3. **Path 3:** No URL, ATS detected on page -> browser finds career page, hands off to ATS client
4. **Path 4:** No URL, no ATS -> browser + paginate + LLM extraction (OpenAI gpt-4o-mini)

If browser navigation is blocked by bot protection, brute-forces all 5 ATS URL patterns as fallback.

#### Browser Concurrency

The service limits concurrent browser instances to prevent OOM errors:
- **Max concurrent browsers:** 4 (configurable in `browser/pool.py`)
- Only used for custom career pages (ATS APIs don't need browsers)
- Requests queue automatically when limit is reached

#### Worker Queue

In-memory async job queue (`worker.py`). Stateless — restarts clear the queue.

| Setting | Value |
|---------|-------|
| Workers | 4 async tasks |
| Career timeout | 180s |
| Job detail timeout | 60s |
| Dedup TTL | 10 min (same company/type) |
| Webhook retries | 3 attempts (5s, 10s backoff) |

**Flow:**
1. Main app calls `POST /queue/career` with company details + webhook URL
2. Job is enqueued (returns immediately with `job_id`)
3. Background worker processes job (ATS API or Patchright browser)
4. On completion, sends HMAC-signed webhook to main app at `/api/internal/scraper/jobs`

#### Deployment

```bash
cd services/scraper
./deploy.sh    # Build via Cloud Build -> push to GCR -> SSH to GCE -> pull + restart
```

#### Local Development

```bash
cd services/scraper

# One-time setup
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
patchright install chrome
cp .env.example .env  # Edit with your OPENAI_API_KEY

# Run the service
./run_local.sh                  # Runs on port 8001 (default)
./run_local.sh --debug-logs     # With debug logging
```

#### Architecture

```
services/scraper/
├── app.py                 # FastAPI entry point, auth middleware, lifespan
├── config.py              # Env vars + GCP Secret Manager fallback
├── worker.py              # In-memory async job queue + webhook delivery
├── exceptions.py          # ScraperException
├── health.py              # System health checks (cpu/mem/disk)
├── logging_config.py      # Logging setup
├── Dockerfile             # python:3.12-slim + Xvfb + Chrome
├── deploy.sh              # GCE deployment script
├── run_local.sh           # Local dev (uvicorn --reload, port 8001)
│
├── ats/                   # ATS HTTP clients (no browser needed)
│   ├── base.py            # AtsMatch dataclass + AtsClient protocol
│   ├── registry.py        # detect() / detect_on_page() / get_by_type()
│   ├── ashby.py           # jobs.ashbyhq.com
│   ├── greenhouse.py      # greenhouse.io
│   ├── lever.py           # lever.co
│   ├── yc.py              # ycombinator.com
│   └── dover.py           # app.dover.com
│
├── browser/               # Patchright + browserforge stealth browser
│   ├── pool.py            # BrowserPool — semaphore(4), lifecycle
│   ├── browser.py         # PlaywrightBrowser — launch, nav, bot detection
│   ├── fingerprint.py     # Fingerprint generation + CDP injection
│   ├── extractor.py       # Text/links/metadata extraction
│   └── pagination.py      # Infinite scroll / load-more / next button
│
├── jobs/                  # Job discovery and detail fetching
│   ├── models.py          # ExtractedJob + DiscoveryResult (Pydantic)
│   ├── discover.py        # discover_jobs() — 4-path routing
│   └── detail.py          # fetch_job_content() — single job detail
│
├── llm/                   # LLM-based extraction
│   └── job_parser.py      # OpenAI gpt-4o-mini structured output
│
└── tests/                 # Unit tests
```

---

## Running Main App + Microservice Locally

Two terminals with matching auth configuration.

### Step 1: Configure Environment Variables

**Main app `.env` (project root):**
```bash
SCRAPER_SERVICE_URL=http://localhost:8001
SCRAPER_AUTH_TOKEN=dev-token
SCRAPER_WEBHOOK_SECRET=dev-webhook-secret
```

**Scraper service `.env` (services/scraper/):**
```bash
ENVIRONMENT=development
SCRAPER_AUTH_TOKEN=dev-token           # Must match main app
WEBHOOK_SECRET=dev-webhook-secret      # Must match SCRAPER_WEBHOOK_SECRET
OPENAI_API_KEY=sk-your-key-here
PORT=8001
```

### Step 2: Start Both Services

**Terminal 1 - Scraper:** `cd services/scraper && ./run_local.sh`
**Terminal 2 - Main app:** `./scripts/run_dev_server.sh`

### Step 3: Verify

1. `curl http://localhost:8001/health/status`
2. Open `http://localhost:5173`, navigate to a company, click "Refresh Jobs"

### Data Flow

```
Browser (localhost:5173)
  └── Click "Refresh Jobs"
        ↓
Main App (localhost:8000)
  └── scraper_client.queue_career_scrape()
        ↓ POST /queue/career
Scraper Service (localhost:8001)
  └── Worker processes job (ATS API or Patchright browser)
        ↓ POST /api/internal/scraper/jobs (HMAC-signed)
Main App (localhost:8000)
  └── Receives webhook, updates database, publishes SSE
        ↓
Browser (localhost:5173)
  └── UI refreshes with new jobs
```

---

## Integration with Main App

```python
# src/melting/connectors/scraper_client.py
result = await scraper_client.queue_career_scrape(
    company_id="uuid",
    domain="stripe.com",
    company_name="Stripe",
    career_page_url="https://stripe.com/jobs"  # optional
)
# Returns: {"job_id": "...", "status": "queued", "is_duplicate": False}
```

**Webhook Callback:** Scraper POSTs to `/api/internal/scraper/jobs` with:
- `job_id`, `company_id`, `status` ("completed" or "failed")
- `jobs` (list of discovered jobs), `career_page_url`, `ats_type`
- `Authorization: Bearer {secret}` + `X-Webhook-Signature: sha256={hmac}`

---

## Monitoring

```bash
# SSH to VM
gcloud compute ssh scraper-service --zone=us-central1-a

# Inside VM
docker ps                                    # Container running?
docker logs scraper --tail 50                # Recent logs
curl http://localhost:8080/health/detailed   # Full status
```

---

## Troubleshooting

**Service not responding:** `docker ps` -> `docker logs scraper --tail 50` -> `docker restart scraper`

**Webhook signature failed:** Ensure `WEBHOOK_SECRET` in scraper matches `SCRAPER_WEBHOOK_SECRET` in main app.

**Browser timeout:** Check concurrency via `/health/status`. If `queued` is high, requests are waiting for browser slots.

**Browser not found:** Ensure `patchright install chrome` was run. In Docker, `PLAYWRIGHT_BROWSERS_PATH` must be set to a path accessible to the non-root user.
