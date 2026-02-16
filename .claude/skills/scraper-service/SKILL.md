---
name: scraper-service
description: Work on the scraper microservice. Use when modifying job discovery, ATS connectors, or scraper deployment.
---

# Scraper Service

STARTER_CHARACTER = 🕷️

## Overview

Separate microservice on GCE VM for job discovery. Communicates with main backend via webhooks.

```
services/scraper/
├── api/routes/           # FastAPI endpoints
├── connectors/           # ATS API clients
│   ├── greenhouse.py
│   ├── lever.py
│   ├── ashby.py
│   ├── dover.py
│   └── yc.py
├── core/                 # Job queue, worker logic
├── scrapers/             # Page scrapers
├── jobs.db               # SQLite job queue
├── deploy.sh             # Deployment script
├── run_local.sh          # Local development
└── Dockerfile
```

## Architecture

```
Main Backend                    Scraper Service (GCE)
     │                                │
     │  POST /queue/scrape            │
     │ ─────────────────────────────▶ │
     │                                │ (processes job)
     │                                │ (Playwright + LLM)
     │                                │
     │  POST /api/internal/webhook    │
     │ ◀───────────────────────────── │
     │                                │
```

### Smart Routing

Scraper detects job board type from URL:

| URL Pattern | Method | Speed |
|-------------|--------|-------|
| `*.greenhouse.io/*` | Greenhouse API | Fast |
| `*.lever.co/*` | Lever API | Fast |
| `*.ashbyhq.com/*` | Ashby API | Fast |
| `jobs.dover.com/*` | Dover API | Fast |
| `workatastartup.com/*` | YC API | Fast |
| Custom careers page | Playwright + LLM | Slow |

## Local Development

```bash
cd services/scraper

# Setup
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run locally
./run_local.sh
```

Default: `http://localhost:8001`

## Key Files

### Connectors (ATS APIs)

Each connector implements:

```python
class GreenhouseConnector:
    async def get_jobs(self, company_domain: str) -> list[dict]:
        """Fetch jobs from Greenhouse API"""
        ...
```

### Scrapers (Playwright)

For custom career pages:

```python
class CareerPageScraper:
    async def scrape(self, url: str) -> list[dict]:
        """Extract jobs using Playwright + LLM"""
        ...
```

### Job Queue

SQLite-based queue in `jobs.db`:

```sql
SELECT * FROM scrape_jobs WHERE status = 'pending' ORDER BY created_at;
```

## Adding New ATS Connector

1. Create `connectors/newats.py`:

```python
from .base import BaseConnector

class NewATSConnector(BaseConnector):
    async def get_jobs(self, company_id: str) -> list[dict]:
        # Implement API calls
        pass
```

2. Register in `connectors/__init__.py`

3. Add URL pattern detection in `core/router.py`

## Deployment

```bash
cd services/scraper
./deploy.sh
```

This:
1. Builds Docker image
2. Pushes to GCR
3. SSHs to GCE VM
4. Pulls and restarts container

## Debugging Production

```bash
# SSH to scraper VM
gcloud compute ssh scraper-vm --zone=us-central1-a

# View logs
sudo journalctl -u scraper -f

# Check container
sudo docker ps
sudo docker logs scraper

# Restart service
sudo systemctl restart scraper
```

## Webhook Format

Scraper POSTs results to main backend:

```json
POST /api/internal/webhook/jobs
{
  "company_id": "uuid",
  "jobs": [
    {
      "title": "Software Engineer",
      "application_url": "https://...",
      "location": "San Francisco, CA",
      "department": "Engineering"
    }
  ],
  "source": "greenhouse"
}
```

## Checklist

- [ ] Changes tested locally with `./run_local.sh`
- [ ] Webhook format unchanged (or backend updated)
- [ ] Deployed with `./deploy.sh`
- [ ] Logs checked: `sudo journalctl -u scraper -f`
