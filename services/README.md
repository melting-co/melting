# Melting Microservices

This directory contains standalone microservices that run separately from the main Cloud Run application.

## Why Microservices?

Some functionality cannot run in Cloud Run's gVisor sandbox environment. Playwright/Chromium browser automation is one such case - it requires system-level access that gVisor restricts. These services run on dedicated GCE VMs where full Linux capabilities are available.

---

## Services

### `scraper/` - Browser Automation Service

A stateless HTTP service for web scraping using Playwright/Chromium.

**Runs on:** GCE VM (`scraper-service` in `us-central1-a`)
**Internal IP:** `10.128.0.2:8080`
**Auth:** Bearer token (`SCRAPER_AUTH_TOKEN`)
**GCP Console:** [Manage VM](https://console.cloud.google.com/compute/instances?project=melting-479219)

#### Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Basic health check (public) |
| `/health/status` | GET | Browser concurrency status (public) |
| `/health/browser` | GET | Deep health check - launches browser (public) |
| `/test-browser` | POST | Test browser launch and navigation |
| `/scrape/career` | POST | Scrape a single company's career page (sync) |
| `/scrape/career/batch` | POST | Scrape multiple companies' career pages |
| `/scrape/gallery` | POST | Scrape startups.gallery for new companies |
| `/scrape/website` | POST | Generic website scraping |
| `/queue/career` | POST | Queue a career scrape job (async, returns job_id) |
| `/queue/stats` | GET | Get job queue statistics |
| `/queue/job/{job_id}` | GET | Get status of a specific job |

#### Browser Concurrency

The service limits concurrent browser instances to prevent OOM errors:
- **Max concurrent browsers:** 2 (configurable in `core/browser_manager.py`)
- Requests queue automatically when limit is reached
- Monitor via `/health/status`:
  ```json
  {
    "status": "ok",
    "browser_concurrency": {
      "active": 1,
      "queued": 0,
      "max": 2,
      "available": 1
    }
  }
  ```

#### Job Queue (On-Demand Scraping)

The scraper maintains a persistent SQLite job queue for async processing:

**Flow:**
1. Main app calls `POST /queue/career` with company details + webhook URL
2. Job is enqueued (returns immediately with `job_id`)
3. Background worker picks up job, processes with Playwright
4. On completion, sends HMAC-signed webhook to main app
5. Main app receives results via `/api/webhooks/scraper/career-result`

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

```bash
cd services/scraper

# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Run locally
ENVIRONMENT=development \
SCRAPER_AUTH_TOKEN=dev-token \
OPENAI_API_KEY=sk-... \
uvicorn main:app --reload --port 8080
```

#### Architecture

```
services/scraper/
├── main.py                 # FastAPI routes
├── models.py               # Pydantic request/response models
├── core/
│   ├── browser_manager.py  # Browser concurrency control (semaphore)
│   ├── config.py           # Environment configuration
│   ├── logging.py          # Logging setup
│   ├── exceptions.py       # Custom exceptions
│   ├── job_queue.py        # SQLite job queue with WAL mode
│   └── background_worker.py # Async worker for processing queued jobs
├── scrapers/
│   ├── career_page/        # Career page scraper + LLM extraction
│   ├── startups_gallery/   # startups.gallery scraper
│   └── infrastructure/     # Shared browser utilities
├── deploy.sh               # Deployment script
├── setup-gce.sh            # GCE VM setup script
├── Dockerfile              # Container image
└── requirements.txt        # Python dependencies
```

---

## Integration with Main App

The main Cloud Run application communicates with these services via HTTP:

```python
# src/melting/connectors/scraper_client.py
from melting.connectors.scraper_client import scraper_client

# Queue a career scrape (async, returns immediately)
result = await scraper_client.queue_career_scrape(
    company_id="uuid",
    domain="stripe.com",
    company_name="Stripe"
)
# Returns: {"job_id": "...", "is_duplicate": False}

# Scrape a company's career page (sync, waits for result)
result = await scraper_client.scrape_career(
    domain="stripe.com",
    company_name="Stripe"
)

# Scrape startups.gallery
items = await scraper_client.scrape_gallery(cutoff_time)
```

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
- Upgrading VM size (current: e2-medium with 4GB RAM)

### OOM Errors

Each browser instance uses ~500MB RAM. With 4GB total and 2 concurrent browsers:
- ~1GB for browsers
- ~3GB for system + container overhead

If seeing OOM, reduce `MAX_CONCURRENT_BROWSERS` or upgrade VM.
