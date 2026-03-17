# Scraper Service v2 Architecture

Job discovery microservice for career pages and ATS platforms. Runs on GCE VMs with Chrome + Xvfb.

## Overview

```
Backend API                    Scraper Service (GCE)
     |                              |
     |  POST /queue/career          |
     |----------------------------->|
     |  { company_id, url, ... }    |
     |                              |
     |  202 { job_id, status }      |
     |<-----------------------------|
     |                              |
     |        [async processing]    |
     |                              |
     |  POST /webhooks/scraper      |
     |<-----------------------------|
     |  { status, jobs[], ... }     |
```

## Two-Path Discovery

```
URL Input
    |
    ├─> ATS Detection (pattern match)
    |     |
    |     └─> Fast HTTP API (1-2s)
    |           ashby, greenhouse, lever, yc, dover
    |
    └─> Browser Path (fallback)
          |
          ├─> Navigate with stealth
          ├─> Paginate (scroll/click/next)
          ├─> Collect page content
          └─> LLM extraction (20-40s total)
```

| Path | Speed | When Used |
|------|-------|-----------|
| ATS | 1-2s | URL matches known pattern (jobs.ashbyhq.com, boards.greenhouse.io, etc.) |
| Browser | 20-40s | Custom career pages, unknown patterns |

## Key Components

### 1. Browser Pool

```
BrowserPool
  └─ Semaphore(max=4)
       └─ PlaywrightBrowser (context manager)
            ├─ Patchright (patched Playwright)
            ├─ Chrome (real, not Chromium)
            ├─ Fingerprint injection (browserforge)
            └─ Auto-cleanup on exit
```

**Anti-bot measures:**
- Real Chrome binary (avoids automation detection)
- Xvfb headed mode (more realistic than headless)
- Browser fingerprinting (user-agent, viewport, etc.)
- 1s rate limit between navigations
- Bot protection detection + wait (15s timeout)
- Optional residential proxy

### 2. Worker Queue

```
WorkerPool (4 workers default)
  └─ asyncio.Queue
       └─ QueuedJob { id, type, payload, webhook_url }
```

**Features:**
- Deduplication (10min TTL per company:job_type)
- 10min timeout per job
- Graceful shutdown (drain queue)

### 3. LLM Extraction

```
Pages → Link Filtering → Chunking (50 links) → OpenAI → Dedup → Jobs
```

- Model: gpt-4o-mini (configurable)
- Max 5 concurrent LLM requests
- Cost tracking per extraction

### 4. Webhook Delivery

```
POST {webhook_url}
Headers:
  Authorization: Bearer {secret}
  X-Webhook-Signature: sha256={hmac}

Body:
  { status, jobs[], ats_type, llm_usage, error }
```

- HMAC-SHA256 signing
- 3 retries with exponential backoff

## Configuration

| Setting | Default | Env Var |
|---------|---------|---------|
| Auth token | dev-token | `SCRAPER_AUTH_TOKEN` |
| OpenAI key | required | `OPENAI_API_KEY` |
| Webhook secret | dev-webhook-secret | `SCRAPER_WEBHOOK_SECRET` |
| LLM model | gpt-4o-mini | `LLM_MODEL` |
| Max workers | 4 | `MAX_WORKERS` |
| Max browsers | 4 | `MAX_BROWSERS` |
| Job timeout | 600s | `JOB_TIMEOUT` |
| Max pages | 20 | `MAX_PAGINATION_PAGES` |
| Proxy | none | `RESIDENTIAL_PROXY_URL` |

## API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/queue/career` | POST | Queue career page discovery |
| `/queue/job-detail` | POST | Queue single job fetch |
| `/scrape/job` | POST | Sync job fetch (blocking) |
| `/health` | GET | Liveness probe |
| `/health/status` | GET | Detailed metrics |

## ATS Clients

| ATS | Detection Pattern | API |
|-----|-------------------|-----|
| Ashby | `jobs.ashbyhq.com/*` | `api.ashbyhq.com/posting-api/job-board/{slug}` |
| Greenhouse | `boards.greenhouse.io/*` | `boards-api.greenhouse.io/v1/boards/{slug}/jobs` |
| Lever | `jobs.lever.co/*` | `api.lever.co/v0/postings/{slug}` |
| YC | `workatastartup.com/companies/*` | GraphQL API |
| Dover | `*.dover.com/*` | Dover API |
| Workday | `*.myworkdayjobs.com/*` | Workday API |
| WTTJ | `welcometothejungle.com/*` | Welcome to the Jungle API |

## Pagination Strategies

The browser handles three patterns automatically:

1. **Infinite scroll** - Detect height changes, keep scrolling
2. **Load More button** - Click button, wait for content
3. **Next button** - Navigate through pages

Max 20 pages (configurable) to control costs.

## Error Handling

| Failure | Recovery |
|---------|----------|
| URL 404 | Try alternative_sources |
| Bot protection | Wait 15s, retry |
| LLM failure | Return empty jobs, error in webhook |
| Webhook failure | 3 retries, then log and drop |
| Job timeout | Send error webhook, cleanup |

## Deployment

**Target:** GCE VM (not Cloud Run - needs Xvfb/Chrome)

**Docker entrypoint:**
```bash
Xvfb :99 -screen 0 1536x864x24 &
export DISPLAY=:99
uvicorn src.app:app --host 0.0.0.0 --port 8080
```

## Performance

| Operation | Duration |
|-----------|----------|
| ATS discovery | 1-2s |
| Browser navigation | 3-5s |
| Pagination (5 pages) | 10-20s |
| LLM extraction (100 jobs) | 5-10s |
| **Total: ATS path** | 2-3s |
| **Total: Browser path** | 20-40s |

Throughput: ~16 jobs/minute with 4 workers

## File Structure

```
services/scraper-v2/
├── src/
│   ├── app.py              # FastAPI app, lifecycle
│   ├── config.py           # Configuration
│   ├── exceptions.py       # Exception types
│   ├── logging_config.py   # Logging setup
│   ├── rate_limiter.py     # Rate limiting
│   ├── api/
│   │   ├── routes.py       # HTTP endpoints
│   │   └── models.py       # Request/response models
│   ├── ats/
│   │   ├── registry.py     # ATS detection
│   │   ├── base.py         # ATS protocol
│   │   ├── ashby.py
│   │   ├── greenhouse.py
│   │   ├── lever.py
│   │   ├── yc.py
│   │   ├── dover.py
│   │   ├── workday.py
│   │   └── wttj.py
│   ├── browser/
│   │   ├── pool.py         # Browser pool
│   │   ├── client.py       # PlaywrightBrowser
│   │   ├── fingerprint.py  # Stealth/fingerprinting
│   │   ├── pagination.py   # Scroll/click/next
│   │   └── extractor.py    # Content extraction
│   ├── discovery/
│   │   ├── router.py       # ATS vs browser routing
│   │   ├── browser.py      # Browser discovery
│   │   └── models.py       # DiscoveryResult
│   ├── llm/
│   │   ├── client.py       # OpenAI client
│   │   ├── extractor.py    # Job extraction
│   │   └── models.py       # LLM models
│   ├── queue/
│   │   ├── worker.py       # Worker pool
│   │   ├── webhook.py      # Webhook delivery
│   │   └── models.py       # Queue models
│   └── jobs/
│       └── detail.py       # Single job fetch
├── deploy/
│   ├── Dockerfile
│   ├── entrypoint.sh
│   ├── cloudbuild.yaml
│   └── setup-gce.sh
└── tests/
```

## Known Limitations

1. **No persistent queue** - In-memory only, jobs lost on restart
2. **Webhook failure** - No replay mechanism after 3 retries
3. **Single proxy** - No rotation support
4. **Fixed pagination limit** - 20 pages for all sites

## Monitoring

```bash
# Health check
curl http://localhost:8080/health/status

# Response
{
  "status": "ok",
  "queue": { "queue_size": 3, "active_jobs": 2, "workers": 4 },
  "browser_pool": { "active": 1, "queued": 2, "max": 4, "available": 3 }
}
```

Logs to stdout (Docker) and `logs/scraper.log` (local).
