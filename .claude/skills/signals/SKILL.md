---
name: signals
description: Run and manage the local signals scraping workflow. Use for daily signal scraping, monitoring results, and manual linking of unresolved signals.
---

# Signals Workflow

STARTER_CHARACTER = 📡

This skill manages the local signals scraping workflow in `services/scraper/local/signals/`.

When starting, announce: "📡 Using signals workflow skill"

## Environment Setup

**Always run from project root with venv and env vars loaded:**

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper
```

Or as a single-line prefix for any command:
```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow [OPTIONS]
```

All commands below use this pattern.

## Commands

Parse the user's request to determine which command to run:

| Intent | Command |
|--------|---------|
| "run signals", "scrape signals", "daily workflow" | `run` |
| "sync companies", "update cache" | `sync-companies` |
| "status", "show stats", "how many signals" | `status` |
| "unlinked", "unresolved", "needs linking" | `unlinked` |
| "link signal", "attach company" | `link` |
| "upload", "push to prod" | `upload` |
| Default (no specific intent) | `status` |

## Command: run

Run the daily signal workflow. **IMPORTANT: Always use `--dry-run` first.**

### Step 1: Scrape and resolve (no upload)

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --dry-run
```

### Step 2: Report results and ASK for confirmation

After dry run, report to the user:
- Sources processed
- Signals scraped
- Signals resolved (with link rate %)
- Signals that would be uploaded

Then **ASK THE USER**: "Ready to upload X signals to production? (yes/no)"

### Step 3: Upload only after explicit approval

Only after user says "yes", "go ahead", "upload", etc.:

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow
```

**NEVER upload without user confirmation.**

## Command: sync-companies

Sync the local company cache from production. Do this before running signals.

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --sync-companies
```

## Command: status

Show storage and cache statistics.

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --status
```

## Command: unlinked

List signals that couldn't be automatically linked to companies.

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --unlinked
```

## Command: upload

Upload previously resolved signals to production.

**CRITICAL: Always confirm with user before uploading.**

1. Show what will be uploaded (source, count, link rate)
2. Ask: "Confirm upload to production?"
3. Only proceed after explicit "yes"

## Workflow Overview

```
┌──────────┐    ┌───────────┐    ┌──────────┐    ┌──────────┐
│  Scrape  │───▶│  Resolve  │───▶│  REVIEW  │───▶│  Upload  │
│          │    │           │    │ (human)  │    │          │
└──────────┘    └───────────┘    └──────────┘    └──────────┘
     │               │                │
     │               │                │
     ▼               ▼                ▼
  --dry-run      --dry-run      User confirms
  (scrape)       (resolve)      before upload
```

## Resolution Flow

1. **Cache lookup** - Check local company cache (synced from prod)
2. **Apollo search** - If not in cache, search Apollo by company name
3. **Local ID** - Create `local:uuid` for new companies
4. **Backend reconciliation** - Production matches local IDs to real companies

## Key Files

| File | Purpose |
|------|---------|
| `daily_workflow.py` | Main orchestrator |
| `company_cache.py` | Local company lookup |
| `local_resolver.py` | Cache + Apollo resolution |
| `local_storage.py` | Signal persistence |
| `apollo_client.py` | Apollo API client |
| `state_manager.py` | Seen URL tracking |

## Sources

```python
DAILY_SOURCES = [
    "yc", "a16z", "techcrunch", "venturefizz",
    "startups_gallery", "welcometothejungle", "wellfound",
    "builtin_nyc", "builtin_sf", "builtin_chicago",
    "builtin_boston", "builtin_la", "builtin_austin",
    "builtin_seattle", "builtin_colorado",
]
```

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `PRODUCTION_URL` | Backend URL for upload/sync |
| `SCRAPER_WEBHOOK_SECRET` | Auth token for internal API |
| `APOLLO_API_KEY` | Apollo API for new company resolution |
| `YC_EMAIL` / `YC_PASSWORD` | YC scraper auth (optional) |
