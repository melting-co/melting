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

#### Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Basic health check (public) |
| `/health/status` | GET | Browser concurrency status (public) |
| `/health/browser` | GET | Deep health check - launches browser (public) |
| `/test-browser` | POST | Test browser launch and navigation |
| `/scrape/career` | POST | Scrape a single company's career page |
| `/scrape/career/batch` | POST | Scrape multiple companies' career pages |
| `/scrape/gallery` | POST | Scrape startups.gallery for new companies |
| `/scrape/website` | POST | Generic website scraping |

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
│   └── exceptions.py       # Custom exceptions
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

# Scrape a company's career page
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
