# Jobs Module

Business logic for job discovery, scraping, and user tracking.

## Files

| File | Purpose |
|------|---------|
| `job_manager.py` | Job CRUD, scraping orchestration, and job board discovery |
| `job_tracking_manager.py` | User-job relationship tracking (interested, applied, etc.) |

## Architecture

```
API Routes / Agent Tools
         │
         ▼
    job_manager ◄────────────────┐
         │                       │
         ▼                       │
    Connectors (clients)    job_tracking_manager
    - greenhouse_client          │
    - lever_client               │
    - ashby_client               ▼
    - openai_client         user_relations_dao
         │
         ▼
      jobs_dao
```

## job_manager.py

Handles all job-related business logic:

### CRUD Operations
- `get_job(job_id)` - Fetch a job by ID
- `create_job(company_id, title, application_url, **kwargs)` - Create or update a job
- `search_jobs(...)` - Query jobs with filters
- `get_active_jobs_by_company(company_id)` - Get active jobs for a company
- `deactivate_job(job_id)` - Mark job as inactive
- `bulk_upsert_jobs(jobs_data)` - Bulk create/update jobs

### Job Discovery
- `find_jobs_for_company(company_id, role_filter, limit)` - Main entry point for finding jobs
  - Returns cached jobs if fresh (< 7 days)
  - Discovers job board URLs if missing
  - Scrapes from Greenhouse/Lever/Ashby
  - Raises `ValidationException` if no supported ATS found

### Scraping (Internal)
- `_scrape_and_persist_jobs(company_id, platform, url)` - Fetch and persist jobs from a platform
- `_discover_job_board_urls(company_id, company)` - Discover ATS URLs for a company
- `_process_scraped_job(company_id, raw_job, platform)` - Map fields and dedupe
- `_map_job_fields(company_id, raw_job, platform)` - Platform-specific field mapping
- `scrape_in_house_jobs(company_id)` - Scrape from company career page (OpenAI-based, not yet integrated)

## job_tracking_manager.py

Manages user-job relationships for application tracking:

### Tracking Operations
- `track_job(user_id, job_id, status, notes)` - Start tracking a job
- `update_tracking(user_id, job_id, status, notes)` - Update tracking status
- `get_tracked_jobs(user_id, status)` - Get user's tracked jobs
- `untrack_job(user_id, job_id)` - Stop tracking a job

### Valid Statuses
- `interested` - User is interested
- `applied` - User has applied
- `interviewing` - In interview process
- `rejected` - Application rejected
- `offer` - Received offer
- `not_interested` - No longer interested

## Supported Job Boards

| Platform | Client | URL Pattern |
|----------|--------|-------------|
| Greenhouse | `greenhouse_client` | `boards.greenhouse.io/{company}` |
| Lever | `lever_client` | `jobs.lever.co/{company}` |
| Ashby | `ashby_client` | `jobs.ashbyhq.com/{company}` |

## Future: In-House Scraping

`scrape_in_house_jobs` exists but is not integrated into `find_jobs_for_company`. When built out, it will:
1. Find career page URL via common patterns (/careers, /jobs, etc.)
2. Use OpenAI to extract job listings
3. Serve as fallback when no supported ATS is found
