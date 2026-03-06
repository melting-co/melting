# Melting Microservices

This directory contains standalone microservices that run separately from the main Cloud Run application.

## Why Microservices?

Some functionality cannot run in Cloud Run's gVisor sandbox environment. Browser automation requires system-level access that gVisor restricts. These services run on dedicated GCE VMs where full Linux capabilities are available.

---

## Services

### `scraper-v2/` - Job Discovery Service

Job discovery service with 2-path routing.

**Key features:**
- **2-path routing**: URL matches ATS → API client, else → browser + LLM
- **Singleton LLM client** with `Semaphore(5)` for rate limiting
- **Pagination limits** (max 20 pages) for cost control
- **Alternative sources fallback** — tries backup URLs if primary fails

**Runs on:** GCE VM (`scraper-service` in `us-central1-a`)
**Internal IP:** `10.128.0.2:8080`
**Auth:** Bearer token (`SCRAPER_AUTH_TOKEN`)

#### Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Basic health check |
| `/health/status` | GET | Browser pool + worker stats |
| `/queue/career` | POST | Queue career scrape (async) |

#### 2-Path Routing

When `/queue/career` is called:
1. **ATS Path:** URL matches known ATS pattern → call ATS HTTP API directly (no browser)
2. **Browser Path:** Custom career page → Patchright browser + pagination + LLM extraction

Supported ATS clients: Ashby, Greenhouse, Lever, Dover, YC

#### Architecture

```
services/scraper-v2/
├── pyproject.toml         # Dependencies (patchright, browserforge, openai)
├── .env.example           # Environment template
│
├── src/
│   ├── app.py             # FastAPI entry point + lifespan
│   ├── config.py          # Env vars + GCP Secret Manager fallback
│   ├── exceptions.py      # ScraperException
│   ├── logging_config.py  # Logging setup
│   ├── rate_limiter.py    # Rate limiting utilities
│   │
│   ├── api/               # HTTP layer
│   │   ├── models.py      # Request/response schemas
│   │   └── routes.py      # FastAPI routes
│   │
│   ├── ats/               # ATS HTTP clients (no browser)
│   │   ├── base.py        # AtsMatch + AtsClient protocol
│   │   ├── registry.py    # detect() / get_client()
│   │   ├── ashby.py       # jobs.ashbyhq.com
│   │   ├── greenhouse.py  # greenhouse.io
│   │   ├── lever.py       # lever.co
│   │   ├── dover.py       # app.dover.com
│   │   └── yc.py          # ycombinator.com
│   │
│   ├── browser/           # Patchright + browserforge stealth
│   │   ├── pool.py        # BrowserPool — semaphore(4)
│   │   ├── client.py      # PlaywrightBrowser lifecycle
│   │   ├── fingerprint.py # Bayesian fingerprint generation
│   │   ├── extractor.py   # Text/links extraction
│   │   └── pagination.py  # Scroll/load-more/next (max 20 pages)
│   │
│   ├── discovery/         # Job discovery logic
│   │   ├── models.py      # ExtractedJob, DiscoveryResult
│   │   ├── router.py      # 2-path routing decision
│   │   ├── browser.py     # Browser path orchestration
│   │   └── guards.py      # URL filtering (individual job detection)
│   │
│   ├── llm/               # LLM extraction
│   │   ├── client.py      # Singleton AsyncOpenAI + Semaphore(5)
│   │   ├── extractor.py   # Chunked extraction (50 links/batch)
│   │   └── models.py      # LLMUsage, LLMExtractionResult
│   │
│   └── queue/             # Async job queue
│       ├── models.py      # QueuedJob, EnqueueResult
│       ├── worker.py      # WorkerPool + graceful shutdown
│       └── webhook.py     # HMAC signing + retry delivery
│
├── tests/                 # 30 integration tests
│
└── deploy/
    ├── Dockerfile         # python:3.12-slim + Xvfb + Chrome
    ├── entrypoint.sh      # Xvfb + uvicorn
    ├── docker-compose.yml # Local testing
    ├── cloudbuild.yaml    # CI/CD
    └── deploy.sh          # Manual GCE deployment
```

#### Configuration

| Setting | Default | Description |
|---------|---------|-------------|
| `LLM_MAX_CONCURRENT` | 5 | Max concurrent OpenAI calls |
| `MAX_WORKERS` | 4 | Worker pool size |
| `MAX_BROWSERS` | 4 | Browser pool size |
| `MAX_PAGINATION_PAGES` | 20 | Max pages before stopping |
| `JOB_TIMEOUT` | 600s | Per-job timeout |
| `WEBHOOK_RETRIES` | 3 | Webhook retry attempts |

#### Deployment

```bash
cd services/scraper-v2
./deploy/deploy.sh    # Build → push to GCR → SSH to GCE → pull + restart
```

#### Local Development

```bash
cd services/scraper-v2

# Setup
python -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
patchright install chrome
cp .env.example .env  # Edit with OPENAI_API_KEY

# Run
uvicorn src.app:app --reload --port 8001

# Test
pytest tests/ -v
```

---

## Running Main App + Scraper Locally

### Step 1: Configure Environment

**Main app `.env` (project root):**
```bash
SCRAPER_SERVICE_URL=http://localhost:8001
SCRAPER_AUTH_TOKEN=dev-token
SCRAPER_WEBHOOK_SECRET=dev-webhook-secret
```

**Scraper `.env` (services/scraper-v2/):**
```bash
ENVIRONMENT=development
SCRAPER_AUTH_TOKEN=dev-token
SCRAPER_WEBHOOK_SECRET=dev-webhook-secret
OPENAI_API_KEY=sk-your-key
```

### Step 2: Start Both Services

```bash
# Terminal 1 - Scraper
cd services/scraper-v2
source venv/bin/activate
uvicorn src.app:app --reload --port 8001

# Terminal 2 - Main app
./scripts/run_dev_server.sh
```

### Step 3: Verify

```bash
curl http://localhost:8001/health
```

### Data Flow

```
Browser (localhost:5173)
  └── Click "Refresh Jobs"
        ↓
Main App (localhost:8000)
  └── scraper_client.queue_career_scrape()
        ↓ POST /queue/career
Scraper (localhost:8001)
  └── Worker: ATS API or browser + LLM
        ↓ POST /api/internal/scraper/jobs (HMAC-signed)
Main App
  └── Updates database, publishes SSE
        ↓
Browser
  └── UI refreshes with jobs
```

---

## Monitoring

```bash
# SSH to VM
gcloud compute ssh scraper-service --zone=us-central1-a

# Container status
docker ps
docker logs scraper --tail 50
curl http://localhost:8080/health/status
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Service not responding | `docker logs scraper --tail 50` → `docker restart scraper` |
| Webhook signature failed | Ensure `SCRAPER_WEBHOOK_SECRET` matches in both services |
| Browser timeout | Check `/health/status` for queue depth |
| LLM rate limited | Check `LLM_MAX_CONCURRENT` setting |
