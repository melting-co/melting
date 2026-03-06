# Single Company Discovery

How to find and save a company's careers page before triggering job discovery.

## When to Use This

- Company has no `career_page_url` set
- Company's jobs are very stale (`last_discovered_at` > 30 days) — career pages may have moved

## Career Page Fields

| Field | Purpose |
|-------|---------|
| `career_page_url` | Primary URL the scraper tries first |
| `alternative_sources` | Fallback URLs if primary fails (array) |

The scraper tries `career_page_url` first. If it fails (404, no jobs, blocked), it tries each URL in `alternative_sources` in order. The URL that succeeds is saved back to `career_page_url` (self-healing).

## Workflow

### 1. Search for Career Sources

```
WebSearch: "{company_name} careers" or "{company_name} jobs"
```

Collect ALL valid URLs from search results.

### 2. Blacklist — Never Use These

**NEVER use these as `career_page_url`** — we can't scrape them:
- LinkedIn (`linkedin.com`)
- Indeed (`indeed.com`)
- Glassdoor (`glassdoor.com`)
- ZipRecruiter (`ziprecruiter.com`)

If only blacklisted URLs appear, WebFetch the company's website to find their careers link.

### 3. Rank URLs by Reliability

**STOP and think.** Rank found URLs by type:

| Priority | URL Type | Examples | Why |
|----------|----------|----------|-----|
| 1 | **ATS URLs** | `jobs.ashbyhq.com/company`, `boards.greenhouse.io/company`, `jobs.lever.co/company`, `company.dover.com`, `*.avature.net`, `*.myworkdayjobs.com`, `welcometothejungle.com/en/companies/company` | Direct API access, most reliable |
| 2 | **Company careers subdomain** | `careers.company.com`, `jobs.company.com` | Usually the real job board |
| 3 | **Company careers path** | `company.com/careers`, `company.com/jobs` | May be landing page vs job listings |

**Common mistake:** Picking a company landing page (e.g., `careers.company.com/job/search`) instead of the actual ATS (e.g., `company.avature.net/careers`). The landing page often just links to the ATS.

### 4. Confirm with User

Before saving, **ask the user to confirm**:

```
Found these career sources for {company_name}:
1. jobs.ashbyhq.com/company (ATS - recommended)
2. careers.company.com (company site)

Using #1 as primary, #2 as fallback. OK?
```

Wait for user confirmation. If user prefers a different URL, use that one.

### 5. Save ALL URLs

**ALWAYS save multiple URLs** when available:

```python
update_company(
    company_id="...",
    action="update",
    career_page_url="https://jobs.ashbyhq.com/company",  # ATS as primary
    alternative_sources=["https://careers.company.com", "https://company.com/careers"]
)
```

### 6. Trigger Discovery

```python
discover_jobs(company_id="...")
```

## When to Refresh

| Condition | Action |
|-----------|--------|
| No `career_page_url` | Search for career pages, save URLs, then discover |
| `last_discovered_at` is null | Call `discover_jobs` |
| `last_discovered_at` > 24 hours ago | Call `discover_jobs` |
| `last_discovered_at` > 30 days ago | **Re-search for career pages** (URLs may have changed), save fresh URLs, then discover |

## Timing Expectations

| Company Type | Expected Time |
|--------------|---------------|
| ATS (Greenhouse, Lever, Ashby) | 5-10 seconds |
| Custom career page | 30 seconds - 2 minutes |
| Large company (100+ jobs) | 10-20 minutes |

After calling `discover_jobs`:
1. Wait at least 30 seconds
2. Check `get_company_jobs(company_id)`
3. If no jobs yet, they're likely still processing — check back later, don't poll

## DO NOT

- **DO NOT retrigger `discover_jobs`** if no jobs appear yet — the scraper is async and large companies take 2-20 minutes. Retriggering wastes the in-progress scrape and hits the 24-hour cooldown.
- **DO NOT use WebFetch** to read careers page content
- **DO NOT extract jobs manually** from WebSearch results
- **DO NOT call save_extracted_jobs** — scraper saves jobs via webhook
- **DO NOT poll repeatedly** — large companies take time, check back later

The scraper handles all job extraction automatically, including:
- JavaScript rendering for SPAs
- Pagination (up to 20 pages)
- LLM extraction for custom career pages
- ATS API calls for known job boards
