# Scraping Architecture Documentation

> **Complete guide to Melting.io's job scraping system**

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Components](#components)
4. [Job Board Connectors](#job-board-connectors)
5. [Job Deduplication Strategy](#job-deduplication-strategy)
6. [Pagination Handling](#pagination-handling)
7. [Error Recovery](#error-recovery)
8. [Adding New Job Boards](#adding-new-job-boards)
9. [API Integration](#api-integration)
10. [Performance Considerations](#performance-considerations)

---

## Overview

Melting.io's scraping system fetches job listings from multiple sources:

### Supported Sources

| Source | Type | Pagination | Description |
|--------|------|------------|-------------|
| **Greenhouse** | ATS Platform | Yes | Hosted job boards at `job-boards.greenhouse.io` |
| **Lever** | ATS Platform | No | Public API at `api.lever.co` |
| **Ashby** | ATS Platform | No | Public API at `api.ashbyhq.com` |
| **In-House** | Custom Sites | N/A | OpenAI-powered extraction from career pages |

### Key Features

- ✅ **Job Deduplication**: Prevents duplicate jobs using external IDs
- ✅ **Incremental Updates**: Only updates changed jobs (not full re-scrape)
- ✅ **Error Recovery**: Continues scraping even if individual jobs fail
- ✅ **Rate Limiting**: Respects job board rate limits (1 second between requests)
- ✅ **Metadata Preservation**: Stores full raw data for debugging/reprocessing
- ✅ **Multi-Source Support**: Unified interface for different job boards

---

## Architecture

### System Layers

```
┌─────────────────────────────────────────────────────┐
│                   API Routes                         │
│    POST /api/companies/{id}/scrape-greenhouse       │
│    POST /api/companies/{id}/scrape-lever            │
│    POST /api/companies/{id}/scrape-ashby            │
│    POST /api/companies/{id}/scrape-in-house         │
└─────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│               ScrapingManager                        │
│   - Orchestrates scraping workflows                 │
│   - Handles pagination                              │
│   - Manages deduplication                           │
│   - Error recovery                                  │
└─────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│           Job Board Connectors                       │
│   - GreenhouseClient                                │
│   - LeverClient                                     │
│   - AshbyClient                                     │
│   - OpenAIClient (for in-house scraping)            │
└─────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────┐
│                 JobsDAO                              │
│   - Database operations                             │
│   - Job creation/update                             │
│   - External ID lookup                              │
└─────────────────────────────────────────────────────┘
```

### File Structure

```
src/melting/
├── core/
│   └── scraping/
│       └── scraping_manager.py       # 673 lines - main orchestrator
├── connectors/
│   ├── greenhouse_client.py          # Greenhouse HTTP client
│   ├── lever_client.py               # Lever API client
│   ├── ashby_client.py               # Ashby API client
│   └── openai_client.py              # OpenAI for in-house scraping
└── api/
    └── routes/
        └── companies.py               # Scraping API endpoints
```

---

## Components

### 1. ScrapingManager

**Location**: `src/melting/core/scraping/scraping_manager.py`

**Purpose**: Orchestrates scraping workflows across different job boards

**Key Methods**:

#### `scrape_company_greenhouse_jobs(company_id, force_rescrape=False)`

Scrapes jobs from Greenhouse job boards with pagination support.

**Workflow**:
1. Validate company has Greenhouse URL
2. Fetch first page (to get total pages count)
3. Process first page jobs (upsert to database)
4. Fetch and process remaining pages
5. Return summary (new, updated, unchanged, errors)

**Pagination**: YES (fetches all pages)

**Example**:
```python
from melting.core.scraping import scraping_manager

result = await scraping_manager.scrape_company_greenhouse_jobs(
    company_id="uuid-here",
    force_rescrape=False
)

# Returns:
# {
#     'company_name': 'Stripe',
#     'total_jobs_found': 45,
#     'new_jobs': 5,
#     'updated_jobs': 2,
#     'unchanged_jobs': 38,
#     'errors': []
# }
```

---

#### `scrape_company_ashby_jobs(company_id, force_rescrape=False)`

Scrapes jobs from Ashby job boards (no pagination - single request).

**Workflow**:
1. Validate company has Ashby URL
2. Fetch all jobs in single request
3. Process all jobs (upsert to database)
4. Return summary

**Pagination**: NO (all jobs in one response)

---

#### `scrape_company_lever_jobs(company_id, force_rescrape=False)`

Scrapes jobs from Lever job boards (no pagination - single request).

**Workflow**:
1. Validate company has Lever URL
2. Fetch all jobs in single request
3. Process all jobs (upsert to database)
4. Return summary

**Pagination**: NO (all jobs in one response)

---

#### `scrape_in_house_jobs(company_id, force_rescrape=False)`

Scrapes jobs from custom career pages using OpenAI.

**Workflow**:
1. Validate company has domain
2. Find career page URL (tries common patterns)
3. Extract jobs using OpenAI
4. Process jobs (upsert to database)
5. Return summary

**Career Page Patterns** (tried in order):
```python
[
    "https://{domain}/careers",
    "https://{domain}/jobs",
    "https://{domain}/work-with-us",
    "https://{domain}/join-us",
    "https://{domain}/open-positions",
    "https://{domain}/team/careers",
    "https://{domain}/company/careers",
    "https://{domain}/about/careers",
]
```

---

#### `_upsert_job(company_id, job_data, source, force_update=False)` (Private)

**Purpose**: Core deduplication and upsert logic

**Returns**: `'new'`, `'updated'`, or `'unchanged'`

**Logic**:
1. Extract/generate external ID from job data
2. Map source-specific fields to our schema
3. Check if job exists by external_id + source
4. If exists and changed → update
5. If exists and unchanged → update scraped_at timestamp only
6. If new → create

See [Job Deduplication Strategy](#job-deduplication-strategy) for details.

---

#### `_job_needs_update(existing, new)` (Private)

**Purpose**: Determine if job needs to be updated

**Comparison Fields**:
- `title`
- `location`
- `description`

If any field changed → returns `True`

---

### 2. Job Board Connectors

Each connector follows a consistent interface:

```python
async def fetch_jobs(url: str, page: int = 1) -> Dict:
    """
    Fetch jobs from job board.

    Returns:
        {
            'total_jobs': int,
            'total_pages': int,  # Optional
            'current_page': int,  # Optional
            'jobs': List[Dict]
        }
    """
```

---

#### GreenhouseClient

**Location**: `src/melting/connectors/greenhouse_client.py`

**How it Works**:
1. Fetches HTML from Greenhouse job board
2. Extracts JSON from `window.__remixContext` script tag
3. Parses job data from `jobPosts.data`
4. Returns structured job data

**Key Features**:
- Rate limiting (1 second between requests)
- Pagination support
- Respects robots.txt (User-Agent header)

**Example URL**: `https://job-boards.greenhouse.io/stripe`

**Response Format**:
```python
{
    'total_jobs': 45,
    'total_pages': 3,
    'current_page': 1,
    'jobs': [
        {
            'id': '12345',
            'title': 'Backend Engineer',
            'location': 'San Francisco',
            'absolute_url': 'https://job-boards.greenhouse.io/stripe/jobs/12345',
            'published_at': '2024-01-15T10:00:00Z',
            'content': '<html>...',  # Job description
            # ... other fields
        }
    ]
}
```

---

#### LeverClient

**Location**: `src/melting/connectors/lever_client.py`

**How it Works**:
1. Calls Lever public API (`api.lever.co/v0/postings/{company}`)
2. Parses JSON response
3. Returns structured job data

**Key Features**:
- No pagination (all jobs in one response)
- Employment type normalization
- Workplace type extraction (Remote/Hybrid/On-site)

**Example URL**: `https://api.lever.co/v0/postings/anthropic`

**Response Format**:
```python
{
    'total_jobs': 20,
    'jobs': [
        {
            'id': 'abc123',
            'title': 'ML Engineer',
            'location': 'Remote',
            'absolute_url': 'https://jobs.lever.co/anthropic/abc123',
            'employment_type': 'Full-time',
            'workplace_type': 'Remote',
            'department': 'Engineering',
            # ... other fields
        }
    ]
}
```

---

#### AshbyClient

**Location**: `src/melting/connectors/ashby_client.py`

**How it Works**:
1. Calls Ashby public API (`api.ashbyhq.com/posting-api/job-board/{company}`)
2. Parses JSON response
3. Extracts company slug for URL construction
4. Returns structured job data

**Key Features**:
- No pagination (all jobs in one response)
- Rich metadata (compensation, team, department)
- Workplace type (Remote/Hybrid/In-Office)

**Example URL**: `https://api.ashbyhq.com/posting-api/job-board/openai`

**Response Format**:
```python
{
    'total_jobs': 30,
    'company_slug': 'openai',
    'jobs': [
        {
            'id': 'xyz789',
            'title': 'Research Engineer',
            'locationName': 'San Francisco',
            'publishedDate': '2024-01-15',
            'employmentType': 'FullTime',
            'workplaceType': 'Hybrid',
            'compensationTierSummary': '$180K - $250K',
            'teamName': 'Research',
            'departmentName': 'Engineering',
            # ... other fields
        }
    ]
}
```

---

#### OpenAIClient (In-House Scraping)

**Location**: `src/melting/connectors/openai_client.py`

**How it Works**:
1. Fetches career page HTML
2. Sends HTML to OpenAI with structured prompt
3. Extracts job listings using GPT-4
4. Returns structured job data

**Use Case**: Companies with custom career pages (no ATS)

**Limitations**:
- Slower than ATS scrapers (API call per company)
- More expensive (OpenAI API costs)
- Quality depends on career page structure

---

## Job Deduplication Strategy

### External ID as Primary Key

Each job is uniquely identified by:
- **`external_id`**: Job ID from source (Greenhouse ID, Lever ID, etc.)
- **`scraper_source`**: Source name ('greenhouse', 'lever', 'ashby', 'in_house')

**Uniqueness Constraint**: `(external_id, scraper_source)` must be unique.

### External ID Generation by Source

#### Greenhouse
```python
external_id = str(job_data['id'])  # e.g., "12345"
```

#### Lever
```python
external_id = str(job_data['id'])  # e.g., "abc123"
```

#### Ashby
```python
external_id = str(job_data['id'])  # e.g., "xyz789"
```

#### In-House (No ID)
```python
# Option 1: Use job URL
if job_data.get('job_url'):
    external_id = job_data['job_url']

# Option 2: Generate hash from title
else:
    import hashlib
    external_id = hashlib.md5(job_data['title'].encode()).hexdigest()
```

---

### Upsert Logic

```python
# Check if job exists
existing_job = await jobs_dao.get_by_external_id(external_id, source)

if existing_job:
    # Job exists - check if update needed
    if force_update or _job_needs_update(existing_job, job_obj):
        # Update changed fields
        await jobs_dao.update(existing_job.id, job_obj)
        return 'updated'
    else:
        # No changes - just update scraped_at
        await jobs_dao.update(existing_job.id, {'scraped_at': datetime.utcnow()})
        return 'unchanged'
else:
    # New job - create it
    await jobs_dao.create(job_obj)
    return 'new'
```

---

### Field Comparison

To determine if update is needed, we compare:

```python
fields_to_compare = ['title', 'location', 'description']
```

**Why these fields?**
- `title`: Job title may be updated/clarified
- `location`: Location may change (Remote → Hybrid)
- `description`: Job description may be updated

**Not compared**:
- `posted_date`: Doesn't change (historical data)
- `application_url`: Used for uniqueness
- `scraper_metadata`: Platform-specific metadata (not core data)

---

### Scraped Timestamp

Every job has:
- **`created_at`**: When job was first scraped
- **`scraped_at`**: When job was last seen on job board

**Purpose**: Track job lifecycle
- If `scraped_at` is recent → job still active
- If `scraped_at` is old → job likely removed (stale)

**Future Enhancement**: Deactivate jobs not seen in X days.

---

## Pagination Handling

### Greenhouse (Paginated)

```python
# 1. Fetch first page to get total pages
first_page = await greenhouse_client.fetch_jobs(url, page=1)
total_pages = first_page['total_pages']

# 2. Process first page
for job in first_page['jobs']:
    await _upsert_job(company_id, job, 'greenhouse')

# 3. Fetch remaining pages sequentially
for page_num in range(2, total_pages + 1):
    page_data = await greenhouse_client.fetch_jobs(url, page=page_num)
    for job in page_data['jobs']:
        await _upsert_job(company_id, job, 'greenhouse')
```

**Rate Limiting**: 1 second delay between requests (in GreenhouseClient)

**Why Sequential?**
- Respects rate limits
- Simpler error handling
- More predictable resource usage

---

### Lever & Ashby (No Pagination)

```python
# Single request returns all jobs
result = await lever_client.fetch_jobs(url)

for job in result['jobs']:
    await _upsert_job(company_id, job, 'lever')
```

**Advantages**:
- Faster (single request)
- Simpler logic
- No rate limiting concerns

---

### In-House (OpenAI Extraction)

```python
# 1. Find career page
career_url = await _find_career_page(domain)

# 2. Extract all jobs in single OpenAI call
jobs_data = await openai_client.extract_jobs_from_career_page(career_url)

# 3. Process all jobs
for job in jobs_data:
    await _upsert_job(company_id, job, 'in_house')
```

**Cost Consideration**: OpenAI API call can be expensive for large career pages.

---

## Error Recovery

### Error Handling Strategy

**Principle**: **Continue scraping even if individual jobs fail**

### Per-Job Error Handling

```python
errors = []

for job_data in page['jobs']:
    try:
        await _upsert_job(company_id, job_data, source)
        new_jobs += 1
    except Exception as e:
        # Log error but continue processing other jobs
        error_msg = f"Failed to process job {job_data.get('title', 'Unknown')}: {str(e)}"
        app_logger.error(error_msg)
        errors.append(error_msg)
        # Continue to next job
```

**Result**: If 1 job out of 100 fails, 99 jobs still get scraped.

---

### Per-Page Error Handling (Greenhouse Only)

```python
for page_num in range(2, total_pages + 1):
    try:
        page_data = await greenhouse_client.fetch_jobs(url, page=page_num)
        # Process jobs...
    except Exception as e:
        error_msg = f"Failed to fetch page {page_num}: {str(e)}"
        app_logger.error(error_msg)
        errors.append(error_msg)
        # Continue to next page
```

**Result**: If page 3 fails, pages 4-10 still get processed.

---

### Exception Types

**ValidationException** (User Errors):
```python
# Re-raise to caller (user needs to fix)
except ValidationException:
    raise
```

**Examples**:
- Company not found
- No job board URL configured
- 404 on job board URL

**SystemOperationException** (System Errors):
```python
# Wrap and re-raise to caller
except Exception as e:
    raise SystemOperationException("Failed to fetch jobs", e)
```

**Examples**:
- HTTP timeout
- JSON parsing error
- Database connection error

---

### Summary Return Format

```python
{
    'company_name': 'Stripe',
    'total_jobs_found': 45,
    'new_jobs': 5,
    'updated_jobs': 2,
    'unchanged_jobs': 38,
    'errors': [
        "Failed to process job 'Unknown Title': KeyError: 'id'",
        "Failed to fetch page 3: HTTPStatusError: 500"
    ]
}
```

**Caller can**:
- Check if any jobs were scraped (`new_jobs + updated_jobs > 0`)
- Inspect errors for debugging
- Retry failed pages/jobs if needed

---

## uAPI Integration

### Scraping Endpoints

All scraping endpoints follow the same pattern:

```
POST /api/companies/{company_id}/scrape-{source}
```

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `company_id` | UUID | Yes | Company to scrape |
| `force_rescrape` | Boolean | No (default: false) | Re-scrape even if unchanged |

### Response Format

```json
{
  "status": "success",
  "message": "Successfully scraped jobs from Greenhouse",
  "data": {
    "company_name": "Stripe",
    "total_jobs_found": 45,
    "new_jobs": 5,
    "updated_jobs": 2,
    "unchanged_jobs": 38,
    "errors": []
  }
}
```

### Error Responses

**Company Not Found** (400):
```json
{
  "status": "failed",
  "message": "Company not found: uuid-here"
}
```

**No Job Board URL** (400):
```json
{
  "status": "failed",
  "message": "Company 'Stripe' does not have a Greenhouse URL configured"
}
```

**Scraping Failed** (500):
```json
{
  "status": "failed",
  "message": "Failed to fetch jobs from Greenhouse"
}
```

---

## Performance Considerations

### Rate Limiting

**Greenhouse**:
- 1 second delay between requests
- Prevents IP banning
- Implemented in `GreenhouseClient._rate_limit()`

**Other Sources**:
- No explicit rate limiting (APIs don't require it)
- Could add if needed

---

### Parallel Scraping

**Current**: Sequential scraping per company

**Future Enhancement**: Parallel scraping across multiple companies

```python
# Example: Scrape 10 companies in parallel
import asyncio

tasks = [
    scraping_manager.scrape_company_greenhouse_jobs(company_id)
    for company_id in company_ids
]

results = await asyncio.gather(*tasks, return_exceptions=True)
```

**Considerations**:
- Database connection pool size
- API rate limits
- Memory usage (large job lists)

---

### Database Optimization

**Current**:
- Individual `upsert` per job
- Can be slow for large scrapes (1000+ jobs)

**Future Enhancement**: Bulk upsert

```python
# Instead of:
for job in jobs:
    await jobs_dao.create(job)

# Use:
await jobs_dao.bulk_upsert(jobs)
```

**Benefit**: 10-100x faster for large batches

---

### Caching

**VCR Cassettes** (Testing):
- E2E tests use VCR to cache HTTP responses
- Speeds up tests (no real API calls)
- Located in `tests/e2e/cassettes/`

**Production Caching** (Future):
- Cache career page URLs (avoid re-discovery)
- Cache OpenAI extractions (24 hour TTL)
- Cache job board schemas (detect structure changes)

---

## Best Practices

### 1. Always Validate Before Scraping

```python
# ✅ Good
if not company.job_board_urls.get('greenhouse'):
    raise ValidationException("No Greenhouse URL configured")

# ❌ Bad
# Assume URL exists - will fail later with cryptic error
```

---

### 2. Use Specific Exception Types

```python
# ✅ Good
except ValidationException:
    raise  # User error - let caller handle
except Exception as e:
    raise SystemOperationException("Scraping failed", e)

# ❌ Bad
except Exception:
    pass  # Swallows error - impossible to debug
```

---

### 3. Log Scraping Progress

```python
# ✅ Good
app_logger.info(f"Starting scrape for {company.name}: {url}")
app_logger.info(f"Scrape complete: {new_jobs} new, {updated_jobs} updated")

# ❌ Bad
# Silent scraping - no visibility into progress
```

---

### 4. Preserve Raw Data

```python
# ✅ Good
job_obj = {
    # ... mapped fields ...
    'raw_data': job_data  # Store full JSON
}

# ❌ Bad
# Only store mapped fields - can't reprocess if schema changes
```

---

### 5. Handle Partial Failures Gracefully

```python
# ✅ Good
for job in jobs:
    try:
        await _upsert_job(job)
    except Exception as e:
        errors.append(str(e))
        # Continue processing other jobs

# ❌ Bad
for job in jobs:
    await _upsert_job(job)  # One failure kills entire scrape
```

---

## Troubleshooting

### Scraping Returns No Jobs

**Possible Causes**:
1. Job board URL is incorrect
2. Job board changed HTML structure
3. Company has no open positions
4. Rate limiting (too many requests)

**Debugging**:
```bash
# Check logs
tail -50 logs/server.log | grep "scrape"

# Test URL manually
curl "https://job-boards.greenhouse.io/stripe"

# Check database
SELECT * FROM jobs WHERE company_id = 'uuid' ORDER BY scraped_at DESC;
```

---

### Jobs Not Updating

**Possible Causes**:
1. `force_rescrape=False` and job unchanged
2. Deduplication working correctly
3. Field comparison not detecting changes

**Solution**:
```python
# Force re-scrape to update all jobs
await scraping_manager.scrape_company_greenhouse_jobs(
    company_id=company_id,
    force_rescrape=True  # Updates all jobs
)
```

---

### HTTP Errors (404, 500)

**404 Not Found**:
- Job board URL is incorrect
- Company no longer uses this ATS
- Job board was taken down

**500 Server Error**:
- Job board is temporarily down
- Rate limiting kicked in
- Internal server error on their side

**Solution**: Retry later, check job board URL

---

### JSON Parsing Errors

**Cause**: Job board changed HTML/JSON structure

**Solution**:
1. Check logs for exact error
2. Manually fetch URL and inspect HTML
3. Update connector client to match new structure
4. Add test case for new structure

---

## Additional Resources

- [Testing Guide](../guides/testing_guide.md) - How to test scraping code
- [CLAUDE.md](../CLAUDE.md) - Architecture and coding guidelines
- [Apollo Integration](apollo_integration.md) - Apollo API integration
- [Database Schema](../scripts/create_database.sql) - Database structure

---

**Last Updated**: November 2025
