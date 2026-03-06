---
name: scraper-service
description: Work on the scraper microservice. Use when modifying job discovery, ATS connectors, or scraper deployment.
---

# Scraper Service (v2)

STARTER_CHARACTER = 🕷️

## Overview

Stateless microservice on GCE VM for job discovery. No database — all persistence lives in the main backend. Communication is via webhooks with HMAC-SHA256 signatures.

```
services/scraper-v2/
├── src/
│   ├── app.py             # FastAPI entry point + lifespan
│   ├── config.py          # Env vars + GCP Secret Manager fallback
│   ├── exceptions.py      # ScraperException
│   ├── logging_config.py  # Logs to melting/logs/scraper.log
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
│   │   └── guards.py      # URL filtering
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
├── tests/                 # Integration tests
│
└── deploy/
    ├── Dockerfile         # python:3.12-slim + Xvfb + Chrome
    ├── entrypoint.sh      # Xvfb + uvicorn
    ├── docker-compose.yml # Local testing
    └── deploy.sh          # Manual GCE deployment
```

## Architecture

```
Main Backend                    Scraper Service (GCE)
     │                                │
     │  POST /queue/career            │
     │ ─────────────────────────────▶ │ (enqueue → worker pool)
     │                                │
     │                                │ Path 1: ATS API (fast)
     │                                │ Path 2: Browser + LLM (slow)
     │                                │
     │  POST /api/internal/scraper/*  │
     │ ◀───────────────────────────── │ (HMAC-signed results)
     │                                │
```

## Job Discovery — 2-Path Routing

**Path 1 — ATS Match (no browser):**
URL matches known ATS pattern → call ATS HTTP client directly.

**Path 2 — Browser + LLM (fallback):**
Custom career page → Patchright browser, paginate (max 20 pages), extract via OpenAI.

## ATS Connectors

| ATS | Detection | API Endpoint |
|-----|-----------|--------------|
| Ashby | `ashbyhq.com` | `api.ashbyhq.com/posting-api/job-board/{slug}` |
| Greenhouse | `greenhouse.io` | `api.greenhouse.io/v1/boards/{slug}/jobs` |
| Lever | `lever.co` | `api.lever.co/v0/postings/{slug}` |
| YC | `ycombinator.com` | HTML parse |
| Dover | `dover.com` | 2-step: slug → company_id → jobs |

## Configuration

| Variable | Dev Default | Prod Source |
|----------|-------------|-------------|
| `SCRAPER_AUTH_TOKEN` | `"dev-token"` | GCP Secret Manager |
| `SCRAPER_WEBHOOK_SECRET` | `"dev-webhook-secret"` | GCP Secret Manager |
| `OPENAI_API_KEY` | `""` | GCP Secret Manager |
| `MAX_WORKERS` | `4` | env var |
| `MAX_BROWSERS` | `4` | env var |
| `MAX_PAGINATION_PAGES` | `20` | env var |

## Webhook Format (v2.0)

All webhooks include `Authorization: Bearer {secret}` and `X-Webhook-Signature: sha256={hmac}`.

**Career scrape** (`POST /api/internal/scraper/jobs`):
```json
{
    "webhook_api_version": "2.0",
    "job_id": "queue-job-uuid",
    "company_id": "uuid",
    "status": "completed|failed",
    "jobs": [...],
    "ats_type": "ashby|greenhouse|lever|yc|dover|company_site|null",
    "career_page_url": "https://...",
    "llm_usage": {"model": "...", "total_tokens": 0, "cost_cents": 0.0}
}
```

**Job detail** (`POST /api/internal/scraper/job-detail`):
```json
{
    "webhook_api_version": "2.0",
    "queue_job_id": "queue-uuid",
    "job_id": "job-uuid",
    "company_id": "company-uuid",
    "status": "completed|failed",
    "raw_content": "...",
    "content_type": "text|html",
    "scraper_source": "ashby|greenhouse|..."
}
```

## Local Development

```bash
cd services/scraper-v2
python -m venv venv && source venv/bin/activate
pip install -e ".[dev]"
patchright install chrome
cp .env.example .env  # Edit with OPENAI_API_KEY

uvicorn src.app:app --reload --port 8001
```

## Deployment

```bash
cd services/scraper-v2
./deploy/deploy.sh    # Build → push to GCR → SSH to GCE → pull + restart
```

## Debugging Production

```bash
gcloud compute ssh scraper-service --zone=us-central1-a
docker logs scraper --tail 50
docker restart scraper
curl http://localhost:8080/health/status
```

## Checklist

- [ ] Changes tested locally
- [ ] Webhook format matches main app models in `src/melting/api/routes/internal.py`
- [ ] ATS clients have rate limiting
- [ ] Deployed with `./deploy/deploy.sh`
- [ ] Logs checked post-deploy
