---
name: scraper-service
description: Work on the scraper microservice. Use when modifying job discovery, ATS connectors, or scraper deployment.
---

# Scraper Service

STARTER_CHARACTER = 🕷️

## Overview

Stateless microservice on GCE VM for job discovery. No database — all persistence lives in the main backend. Communication is via webhooks with HMAC-SHA256 signatures.

```
services/scraper/
├── app.py                 # FastAPI entry point, auth middleware, lifespan
├── config.py              # Env vars + GCP Secret Manager fallback
├── worker.py              # In-memory async job queue + webhook delivery
├── exceptions.py          # ScraperException (single exception type)
├── health.py              # System health checks (cpu/mem/disk)
├── logging_config.py      # Logging setup
├── rate_limiter.py        # Sliding window + min-delay rate limiter
├── Dockerfile             # python:3.12-slim + Xvfb + Chrome
├── run_local.sh           # Local dev (uvicorn --reload, port 8001)
│
├── ats/                   # ATS HTTP clients (no browser needed)
│   ├── base.py            # AtsMatch dataclass + AtsClient protocol
│   ├── registry.py        # detect() / detect_on_page() / get_by_type()
│   ├── ashby.py           # jobs.ashbyhq.com
│   ├── greenhouse.py      # greenhouse.io
│   ├── lever.py           # lever.co
│   ├── yc.py              # ycombinator.com / workatastartup.com
│   └── dover.py           # app.dover.com
│
├── browser/               # Patchright + browserforge stealth browser
│   ├── pool.py            # BrowserPool — semaphore(4), lifecycle mgmt
│   ├── browser.py         # PlaywrightBrowser — launch, fingerprint, nav
│   ├── fingerprint.py     # Fingerprint generation + CDP injection
│   ├── extractor.py       # Text/links/metadata extraction from pages
│   └── pagination.py      # Infinite scroll / load-more / next button
│
├── jobs/                  # Job discovery and detail fetching
│   ├── models.py          # ExtractedJob + DiscoveryResult (Pydantic)
│   ├── discover.py        # discover_jobs() — 4-path routing
│   └── detail.py          # fetch_job_content() — single job detail
│
└── llm/                   # LLM-based extraction
    └── job_parser.py      # OpenAI gpt-4o-mini structured output
```

## Architecture

```
Main Backend                    Scraper Service (GCE)
     │                                │
     │  POST /queue/career            │
     │ ─────────────────────────────▶ │ (enqueue → worker pool)
     │                                │
     │                                │ Path 1-3: ATS API (fast)
     │                                │ Path 4: Browser + LLM (slow)
     │                                │
     │  POST /api/internal/webhook    │
     │ ◀───────────────────────────── │ (HMAC-signed results)
     │                                │
```

## Job Discovery — 4-Path Routing

`discover_jobs()` in `jobs/discover.py` routes each company through the fastest viable path:

**Path 1 — Known ATS URL (no browser):**
Career page URL provided + matches ATS pattern → call ATS HTTP client directly.

**Path 2 — Known non-ATS URL (browser):**
Career page URL provided but no ATS match → navigate browser, check for ATS iframes/links on page, fall back to LLM extraction.

**Path 3 — ATS detected via browser:**
No URL given → navigate to homepage, find careers link (scored by keywords), navigate to careers page, detect ATS from iframes/links → hand off to ATS client.

**Path 4 — Full LLM extraction (fallback):**
No ATS detected → paginate career page (up to 20 pages via scroll/load-more/next), extract text+links, send to OpenAI gpt-4o-mini for structured extraction.

**Bot protection fallback:**
If browser navigation fails (Cloudflare/Vercel block), brute-forces all 5 ATS URL patterns with the company slug.

### Career Page Discovery

1. Navigate to `https://{domain}`
2. Wait for JS SPAs to render (3s + wait for `a[href]`)
3. Score all links by keywords: `careers=3`, `jobs=3`, `career=3`, `job=2`, `opening=2`, `hiring=2`
4. If no scored links: try 7 hardcoded fallback URL patterns
5. If nothing found: triggers ATS brute-force fallback

## ATS Connectors

| ATS | Detection | API Endpoint |
|-----|-----------|--------------|
| Ashby | `ashbyhq.com` in host | `api.ashbyhq.com/posting-api/job-board/{slug}` |
| Greenhouse | `greenhouse.io` in host | `api.greenhouse.io/v1/boards/{slug}/jobs` |
| Lever | `lever.co` in host | `api.lever.co/v0/postings/{slug}` |
| YC | `ycombinator.com` or `workatastartup.com` | HTML fetch, parse `data-page=` attr |
| Dover | `dover.com` in host | 2-step: slug → company_id → job-groups |

Each connector: singleton httpx client, 1s rate limit, `detect(url) → AtsMatch`, `fetch_jobs(url) → {jobs, total_jobs}`.

On-page detection (`registry.detect_on_page(page)`): checks all `iframe[src]` and `a[href]` on the page.

## Browser Stack

**Patchright** (patched Playwright) — patches CDP leaks (`Runtime.enable`, `Console.enable`), removes `--enable-automation`.

**browserforge** — Bayesian fingerprint generator. Each `new_page()` gets a unique fingerprint (UA, viewport, WebGL, canvas, screen, codecs).

**Fingerprint injection via CDP** (`browser/fingerprint.py`):
```python
# Uses CDP directly — Playwright's add_init_script breaks Chrome DNS on macOS
cdp = await page.context.new_cdp_session(page)
await cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": inject_script})
```

**BrowserPool** (`browser/pool.py`): semaphore-based, max 4 concurrent Chrome instances (~500MB each).

**Headed mode via Xvfb**: Dockerfile wraps uvicorn with `xvfb-run` so Chrome runs headed, bypassing headless detection.

Launch args: `--disable-blink-features=AutomationControlled`, `--no-sandbox`, `--disable-dev-shm-usage`, `--disable-infobars`.

## Worker System

| Setting | Value |
|---------|-------|
| Workers | 4 async tasks |
| Career timeout | 180s |
| Job detail timeout | 60s |
| Dedup TTL | 10 min (same company/type) |
| Webhook retries | 3 attempts (5s, 10s backoff) |

In-memory `asyncio.Queue`. Stateless — restarts clear the queue. Dedup by `{company_id}:{job_type}` key.

## Configuration

| Variable | Dev Default | Prod Source |
|----------|-------------|-------------|
| `SCRAPER_AUTH_TOKEN` | `"dev-token"` | GCP Secret Manager |
| `OPENAI_API_KEY` | `""` | GCP Secret Manager |
| `WEBHOOK_SECRET` | `"dev-webhook-secret"` | GCP Secret Manager |
| `RESIDENTIAL_PROXY_URL` | optional | GCP Secret Manager |
| `PORT` | `8080` | env var |

Config loads from `services/scraper/.env` first, then env vars. In production, falls back to GCP Secret Manager via VM service account.

## Webhook Format

All webhooks include `X-Webhook-Signature: sha256={hmac}` and `Authorization: Bearer {secret}`.

**Career scrape** (`POST /api/internal/scraper/jobs`):
```json
{
    "webhook_api_version": "1.0",
    "job_id": "scraper-queue-job-uuid",
    "company_id": "uuid",
    "status": "completed|failed",
    "jobs": [
        {
            "title": "Senior Engineer",
            "application_url": "https://...",
            "location": "San Francisco, CA",
            "department": "Engineering",
            "employment_type": "Full-time",
            "remote_status": "Hybrid"
        }
    ],
    "ats_type": "ashby|greenhouse|lever|yc|dover|company_site|null",
    "career_page_url": "https://...",
    "error": null
}
```

## Local Development

```bash
cd services/scraper
source venv/bin/activate
./run_local.sh          # uvicorn on port 8001
```

Requires `.env` with `SCRAPER_AUTH_TOKEN`, `OPENAI_API_KEY` (for Path 4), `WEBHOOK_SECRET`.

## Deployment

```bash
cd services/scraper
./deploy.sh             # Build → push to GCR → SSH to GCE → pull + restart
```

## Debugging Production

```bash
gcloud compute ssh scraper-service --zone=us-central1-a
docker logs scraper
docker restart scraper
```

## Adding a New ATS Connector

1. Create `ats/newats.py` — implement `detect(url) → AtsMatch`, `fetch_jobs(url)`, `normalize(jobs)`
2. Register in `ats/registry.py` — add to `_CLIENTS` list
3. Add URL pattern to brute-force fallback in `jobs/discover.py` (`_try_ats_fallback`)

## Checklist

- [ ] Changes tested locally with `./run_local.sh`
- [ ] Webhook format unchanged (or backend updated)
- [ ] ATS clients have rate limiting (`InMemoryRateLimiter`)
- [ ] No `add_init_script` calls (use CDP injection instead)
- [ ] Deployed with `./deploy.sh`
- [ ] Logs checked post-deploy
