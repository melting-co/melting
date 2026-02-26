# Pipeline Design - Historical

> **Note:** This documents the original `pipeline.py` design. The daily workflow has since moved to `daily_workflow.py` which adds local company resolution, deduplication, and storage management. See `.claude/skills/signals/SKILL.md` for current documentation.

## Evolution

### Original Design (pipeline.py)

Simple three-step process:
1. **Scrape** → Save to `output/{date}_signals.json`
2. **Upload** → POST to production webhook
3. **Process** → Trigger backend company linking

### Current Design (daily_workflow.py)

Enhanced flow with local resolution:
1. **Scrape** → Run source scrapers
2. **Filter URLs** → Skip seen URLs (state tracking)
3. **Resolve** → Match companies locally (cache + Apollo)
4. **Store** → Save to `storage/resolved/`
5. **Deduplicate** → Filter already-uploaded + merge cross-source duplicates
6. **Upload** → POST with full company data (enrichment fields included)
7. **Backend** → `signals_manager.bulk_upsert_companies()` upserts companies, links signals

Key improvements:
- **Local cache** synced from production with full Apollo enrichment data
- **Apollo fallback** for new companies (captures all enrichment fields)
- **Two-level deduplication**:
  - Historical: filter signals already in `storage/uploaded/`
  - Cross-source: merge same event from different scrapers
- **Batch storage** with status tracking (pending/resolved/uploaded)
- **Full enrichment data** preserved through the pipeline (revenue, funding_stage, technologies, etc.)

---

## Original Files (Still Present)

### upload.py
Webhook uploader with retry logic - still used by both pipelines.

```python
class SignalUploader:
    async def upload(source, signals, companies=None, dry_run=False) -> UploadResult
    async def trigger_processing(dry_run=False) -> ProcessResult
```

### pipeline.py
Original CLI - still works but superseded by daily_workflow.py.

```bash
# Old way (no local resolution)
python -m local.signals.pipeline --scrape-only

# New way (with local resolution)
python -m local.signals.daily_workflow --dry-run
```

---

## Current Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Scrapers  │────▶│   Resolver  │────▶│   Storage   │
│ (per source)│     │ Cache+Apollo│     │ Local JSON  │
└─────────────┘     └─────────────┘     └─────────────┘
      │                                       │
      └───────────────┬───────────────────────┘
                      ▼
              ┌─────────────┐
              │   Uploader  │
              │ + Dedup     │
              └─────────────┘
                      │
                      ▼
              ┌─────────────┐
              │  Production │
              │   Webhook   │
              └─────────────┘
```

### Key Components

| Component | File | Purpose |
|-----------|------|---------|
| Scrapers | `source_scrapers/*.py` | Extract signals from websites |
| State | `state_manager.py` | Track seen URLs to avoid duplicates |
| Cache | `company_cache.py` | Local company lookup (synced from prod) |
| Apollo | `apollo_client.py` | Resolve new companies via Apollo API (full enrichment) |
| Resolver | `local_resolver.py` | Cache + Apollo resolution flow |
| Storage | `local_storage.py` | Manage pending/resolved/uploaded batches |
| Dedup | `deduplication.py` | Remove duplicate signals across sources |
| Upload | `upload.py` | POST signals to production webhook |
| Workflow | `daily_workflow.py` | Orchestrate the full pipeline |
| Backend | `signals_manager.py` | Bulk upsert companies, receive/process signals |

---

## Environment Variables

```bash
# Required
PRODUCTION_URL=https://melting.live
SCRAPER_WEBHOOK_SECRET=xxx

# For new company resolution
APOLLO_API_KEY=xxx

# For YC scraper
YC_EMAIL=xxx
YC_PASSWORD=xxx
```

---

## Error Handling

1. **Scraper failures**: Log error, continue with other sources
2. **Resolution failures**: Signal uploads without company_id
3. **Upload failures**: Retry with backoff, fail after 3 attempts
4. **Processing failures**: Log error, return partial results
