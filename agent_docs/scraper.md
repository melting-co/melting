# Scraper Service

Job discovery microservice. Fetches job listings from company career pages via ATS APIs or browser automation + LLM extraction.

## Architecture

```
Backend                          Scraper (GCE VM)                    Backend
───────                          ────────────────                    ───────
POST /queue/career ────────────▶ Queue → Worker Pool
                                    │
                                    ├─ ATS match? → HTTP API (fast)
                                    │
                                    └─ No match? → Browser + LLM
                                                      │
                                 HMAC-signed webhook ◀─┘
                                    │
POST /api/internal/scraper/jobs ◀───┘
```

**Location:** `services/scraper-v2/`

**Stack:** FastAPI, Patchright (patched Playwright), browserforge, OpenAI, httpx

**Deployment:** GCE VM with Docker + Xvfb (not Cloud Run — gVisor doesn't support Chrome)

## Two-Path Job Discovery

Every career page scrape routes through one of two paths:

### Path 1: ATS HTTP Client (fast, no browser)

URL matches a known ATS pattern → use the ATS's public HTTP API directly.

Supported ATS platforms:

| ATS | Detection Pattern | API Approach |
|-----|------------------|--------------|
| Greenhouse | `job-boards.greenhouse.io/{slug}` | Public JSON API |
| Lever | `jobs.lever.co/{slug}` | Public JSON API |
| Ashby | `jobs.ashbyhq.com/{slug}` | Public JSON API |
| Dover | `app.dover.com/apply/{slug}` | Public JSON API |
| YC | `workatastartup.com/companies/{slug}` | Public JSON API |
| Workday | `*.myworkdayjobs.com/*` | Public JSON API |
| WTTJ | `wttj.co/*/company/{slug}` | Public JSON API |

### Path 2: Browser + LLM (custom career pages)

No ATS match → launch browser, paginate, extract with LLM.

1. Browser navigates to career page
2. Pagination handler tries: infinite scroll → load more button → next button (up to 20 pages)
3. Extract all page content (text + links)
4. Filter links to job candidates (remove nav, social, legal)
5. Chunk links (50 per prompt) and send to LLM for structured extraction
6. Return normalized job list

**Fallback:** If primary URL fails, tries `alternative_sources` URLs sequentially.

## ATS Connector Pattern

All connectors implement the same interface:

```python
class AtsClient(Protocol):
    async def fetch_jobs(url: str) -> Dict       # {"jobs": [...], "total_jobs": N}
    async def fetch_job_content(url: str) -> Dict # Full job details
    def detect(url: str) -> Optional[AtsMatch]    # URL pattern matching
    def normalize(jobs: List[dict], slug: str) -> List[dict]  # Standard format
    async def close() -> None
```

**Registry** (`src/ats/registry.py`): Maps URL patterns to connectors. Detection tries each connector's `detect()` method, or uses a `detected_ats` hint from the backend.

**Adding a new connector:**
1. Create `src/ats/{name}.py` implementing the protocol
2. Register in `src/ats/registry.py`
3. Add URL detection patterns in `detect()`
4. Implement `normalize()` to standard job schema

## Job Detail Fetching

Single job content extraction (for enrichment). Two modes:

- **ATS match** → use ATS client's `fetch_job_content()` (parses embedded JSON: `__remixContext` for Greenhouse, `__appData` for Ashby, JSON-LD for Lever)
- **No match** → browser navigation, wait 3s for JS rendering, extract body text (100KB limit)

**API:** `POST /scrape/job` (synchronous) or `POST /queue/job-detail` (async with webhook)

## Queue System

**Location:** `src/queue/`

| Component | Purpose |
|-----------|---------|
| `models.py` | `QueuedJob`, `EnqueueResult` |
| `worker.py` | Async worker pool with dedup |
| `webhook.py` | HMAC-signed result delivery |

- **Deduplication:** 10-minute TTL per `company_id:job_type` — prevents duplicate scrapes
- **Concurrency:** Configurable workers (default 4, `MAX_WORKERS`)
- **Job timeout:** 10 minutes per job (`JOB_TIMEOUT`)
- **Graceful shutdown:** Drains queue before exit (300s timeout)

## Webhook Delivery

Scraper → backend results are delivered via HMAC-signed webhooks.

**Endpoints:**
- `POST /api/internal/scraper/jobs` — career page results
- `POST /api/internal/scraper/job-detail` — job enrichment results

**Signing:**
- Payload normalized: `json.dumps(payload, sort_keys=True, separators=(",", ":"))`
- Signature: `HMAC-SHA256(webhook_secret, normalized_payload)`
- Headers: `Authorization: Bearer {token}`, `X-Webhook-Signature: sha256={hex}`

**Verification** (backend `src/melting/api/routes/internal.py`):
- Checks Bearer token AND HMAC signature (constant-time comparison)
- Re-normalizes raw request body to verify signature

**Retry:** Exponential backoff (1s, 2s, 4s), 3 attempts, 30s timeout per request.

## Browser Automation

**Library:** Patchright (patched Playwright) + browserforge fingerprinting

**Anti-bot hardening:**
- Real Chrome (not Chromium) — avoids automation detection
- Disables blink automation flags
- Realistic browser fingerprints (user agent, viewport, timezone, locale) via browserforge
- JavaScript overrides injected via Chrome DevTools Protocol
- Optional residential proxy (`RESIDENTIAL_PROXY_URL`)

**Pool** (`src/browser/pool.py`): Semaphore-controlled concurrent browser instances (default 4, `MAX_BROWSERS`).

**Pagination** (`src/browser/pagination.py`): Tries three methods in order:
1. Infinite scroll (detect height increase)
2. Load More button (click and collect)
3. Next button (sequential pagination)

Stops at max 20 pages or when duplicate content detected.

## LLM Extraction

**Location:** `src/llm/`

When browser path is used, LLM extracts structured jobs from page links.

- **Model:** gpt-4o-mini (default, configurable via `LLM_MODEL`)
- **Concurrency:** Global semaphore (default 5, `LLM_MAX_CONCURRENT`)
- **Link filtering:** Blocklist removes non-job links (social, nav, legal, mail/tel)
- **Chunking:** 50 links per prompt (`CHUNK_SIZE`)
- **Output:** Structured jobs with title, application_url, location, department, employment_type, remote_status
- **Cost tracking:** Per-request token counts and cost in cents

## API Endpoints

All endpoints require Bearer token auth (`SCRAPER_AUTH_TOKEN`).

| Method | Path | Mode | Description |
|--------|------|------|-------------|
| POST | `/queue/career` | Async | Queue career page scrape (webhook callback) |
| POST | `/queue/job-detail` | Async | Queue single job detail scrape (webhook callback) |
| POST | `/scrape/job` | Sync | Fetch job content (blocks until complete) |
| GET | `/health` | — | Simple health check |
| GET | `/health/status` | — | Detailed status (queue size, browser pool, workers) |

## Backend Integration

**Backend client:** `src/melting/connectors/scraper_client.py`

| Method | Scraper Endpoint | Callback |
|--------|-----------------|----------|
| `queue_career_scrape()` | POST /queue/career | /api/internal/scraper/jobs |
| `queue_job_detail_scrape()` | POST /queue/job-detail | /api/internal/scraper/job-detail |
| `fetch_job_content()` | POST /scrape/job | — (synchronous) |

**Payload for career scrape:**
```python
{
    "company_id": "uuid",
    "company_name": "Acme Corp",
    "career_page_url": "https://acme.com/careers",
    "detected_ats": "greenhouse",        # optional hint
    "alternative_sources": ["https://..."]  # fallback URLs
}
```

## Configuration

**Location:** `src/config.py`

Environment-based. Development reads `.env`, production reads GCP Secret Manager.

**Secrets** (Secret Manager):
- `SCRAPER_AUTH_TOKEN` — API authentication
- `OPENAI_API_KEY` — LLM extraction
- `SCRAPER_WEBHOOK_SECRET` — Webhook HMAC signing
- `RESIDENTIAL_PROXY_URL` — Optional proxy

**Tuning parameters:**

| Env Var | Default | Purpose |
|---------|---------|---------|
| `MAX_WORKERS` | 4 | Concurrent queue workers |
| `MAX_BROWSERS` | 4 | Concurrent browser instances |
| `LLM_MAX_CONCURRENT` | 5 | Concurrent LLM requests |
| `LLM_MODEL` | gpt-4o-mini | OpenAI model |
| `MAX_PAGINATION_PAGES` | 20 | Max pages per career site |
| `JOB_TIMEOUT` | 600s | Per-job timeout |
| `BROWSER_TIMEOUT` | 30s | Per-page timeout |

## Deployment

**Target:** GCE VM (e2-medium) — Cloud Run's gVisor sandbox doesn't support Chrome.

**Deploy script** (`deploy/deploy.sh`):
1. Build image via Cloud Build
2. Push to GCR (`gcr.io/melting-479219/scraper-service`)
3. SSH to GCE VM, pull image, restart container

**Docker:** Multi-stage Python 3.12 image with Chrome deps, Xvfb, Patchright. Runs as non-root user. Entrypoint starts Xvfb + uvicorn.

## File Structure

```
services/scraper-v2/
├── src/
│   ├── app.py              # FastAPI entry point
│   ├── config.py            # Environment + Secret Manager config
│   ├── api/
│   │   └── routes.py        # API endpoints
│   ├── ats/                 # ATS HTTP connectors
│   │   ├── base.py          # AtsClient protocol
│   │   ├── registry.py      # URL → connector mapping
│   │   ├── greenhouse.py
│   │   ├── lever.py
│   │   ├── ashby.py
│   │   ├── dover.py
│   │   ├── yc.py
│   │   ├── workday.py
│   │   └── wttj.py
│   ├── browser/             # Playwright automation
│   │   ├── client.py        # Browser launch + navigation
│   │   ├── pool.py          # Concurrent browser pool
│   │   ├── fingerprint.py   # Anti-bot fingerprinting
│   │   ├── extractor.py     # Page content extraction
│   │   └── pagination.py    # Infinite scroll / load more / next
│   ├── discovery/           # Career page → job list
│   │   ├── router.py        # Two-path routing (ATS vs browser)
│   │   └── models.py        # ExtractedJob, DiscoveryResult
│   ├── jobs/                # Single job detail
│   │   └── detail.py        # ATS or browser extraction
│   ├── llm/                 # LLM job extraction
│   │   ├── client.py        # OpenAI client + rate limiting
│   │   └── extractor.py     # Link filtering, chunking, prompts
│   └── queue/               # Async job queue
│       ├── models.py        # QueuedJob, EnqueueResult
│       ├── worker.py        # Worker pool + dedup
│       └── webhook.py       # HMAC-signed delivery
├── deploy/
│   ├── Dockerfile
│   ├── deploy.sh
│   ├── cloudbuild.yaml
│   ├── entrypoint.sh
│   └── setup-gce.sh
└── requirements.txt
```
