# Intelligence Module

Daily intelligence pipeline for discovering companies and jobs from external sources.

## Overview

The intelligence module runs a single-pass pipeline that:
1. Scrapes companies from external sources (startups.gallery)
2. Deduplicates by domain
3. For each company: find/create → enrich via Apollo → discover jobs
4. Updates daily intelligence report

## Architecture

```
IntelligenceManager.run_daily_intelligence()
    │
    ├── StartupsGalleryScraper.run_incremental_scrape()
    │       └── Returns companies with domains from last 24h
    │
    ├── Dedupe by domain
    │
    ├── For each company:
    │       ├── _find_or_create_company()
    │       │       ├── Check DB by domain (cache hit)
    │       │       └── Search Apollo → Create company
    │       │
    │       ├── company_manager.enrich_from_apollo()
    │       │
    │       └── job_manager.find_jobs_for_company()
    │
    └── daily_intelligence_dao.create_or_update_report()
```

## Files

| File | Description |
|------|-------------|
| `intelligence_manager.py` | Main pipeline orchestrator and singleton |
| `__init__.py` | Module init |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/intelligence/daily-intelligence?limit=N` | Get recent reports |
| POST | `/api/intelligence/daily-intelligence/run` | Trigger pipeline (admin only) |

## Scheduler

The pipeline runs daily at 6:00 AM via APScheduler (configured in `tasks/scheduler.py`).

## Error Handling

- **Scraper failure**: Raises `SystemOperationException`, pipeline stops
- **Single company failure**: Logged, pipeline continues to next company
- **Enrichment failure**: Logged, company marked as not enriched
- **Job discovery failure**: Logged, jobs_count = 0

## Key Methods

### `run_daily_intelligence()`
Main entry point. Called by scheduler or admin endpoint.

Returns:
```python
{
    "companies_processed": int,
    "jobs_discovered": int,
}
```

### `_find_or_create_company(data)`
Finds existing company by domain or creates new one with Apollo org ID.

Returns: `Tuple[Company, is_new: bool]`

### `get_reports(limit)`
Pass-through to DAO for fetching daily reports.

## Dependencies

- `StartupsGalleryScraper` - External source scraper
- `company_manager` - Apollo enrichment
- `job_manager` - Job discovery
- `companies_dao` - Company CRUD
- `daily_intelligence_dao` - Report storage
- `apollo_client` - Apollo API for org search
