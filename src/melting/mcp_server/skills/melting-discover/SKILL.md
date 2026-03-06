---
name: melting-discover
description: Sweeps all tracked companies for new job listings using Melting MCP tools. Activates when the user wants to discover new jobs, refresh job listings, or scan their tracked companies for open positions. Triggers discovery for stale companies in batches of 4, waits for scraper results, then matches new jobs against the user's profile and tracks them autonomously. Fully autonomous — processes all companies without stopping.
---

# Discover New Jobs

Sweep all tracked companies for new job listings. Trigger discovery for stale companies, match new jobs against your profile, and track matches — all autonomously.

## References

- [Single Company Discovery](references/single-company-discovery.md) — How to find and save career page URLs

## Prerequisites

1. Call `get_user_profile` to load target roles, seniority, remote preference, and locations.
2. Call `get_tracked_companies` to get the full company list.

If no tracked companies, tell the user "No tracked companies! Track some companies first." and stop.

## Phase 1: Categorize Companies

For each tracked company, call `get_company(company_id)` and `get_company_jobs(company_id)`:

| Condition | Category | Action |
|-----------|----------|--------|
| No `career_page_url` | **needs_source** | Find career pages first (Phase 2) |
| `last_discovered_at` > 30 days | **needs_refresh** | Re-search career pages, URLs may have changed (Phase 2) |
| `last_discovered_at` > 24 hours | **needs_discovery** | Ready for discovery (Phase 3) |
| `last_discovered_at` < 24 hours | **fresh** | Skip to matching (Phase 4) |

Print:
```
Checked N tracked companies: X need career page search, Y need discovery, Z are fresh.
```

## Phase 2: Find Career Pages

For companies with no `career_page_url` OR `last_discovered_at` > 30 days:

### Step 1: Search for Career Sources

```
WebSearch: "{company_name} careers" or "{company_name} jobs"
```

Collect ALL valid URLs from search results. **Blacklist** (never use): LinkedIn, Indeed, Glassdoor, ZipRecruiter.

If no good URLs found, WebFetch the company's website to find their careers link.

### Step 2: Rank URLs by Reliability

**STOP and think.** Rank all found URLs by type:

| Priority | URL Type | Examples | Why |
|----------|----------|----------|-----|
| 1 | **ATS URLs** | `jobs.ashbyhq.com/company`, `boards.greenhouse.io/company`, `jobs.lever.co/company`, `company.dover.com`, `*.avature.net`, `*.myworkdayjobs.com`, `welcometothejungle.com/en/companies/company` | Direct API access, most reliable |
| 2 | **Company careers subdomain** | `careers.company.com`, `jobs.company.com` | Usually the real job board |
| 3 | **Company careers path** | `company.com/careers`, `company.com/jobs` | May be landing page vs job listings |

**Common mistake:** Picking a company landing page (e.g., `careers.company.com/job/search`) instead of the actual ATS (e.g., `company.avature.net/careers`). The landing page often just links to the ATS.

### Step 3: Confirm with User

Before saving, **ask the user to confirm**:

```
Found these career sources for {company_name}:
1. jobs.ashbyhq.com/company (ATS - recommended)
2. careers.company.com (company site)
3. company.com/careers (may be landing page)

Using #1 as primary, #2-3 as fallbacks. OK?
```

Wait for user confirmation. If user says to use a different URL, use that one.

### Step 4: Save ALL URLs

**ALWAYS save multiple URLs** when available — the scraper will try alternatives if primary fails:

```python
update_company(
    company_id="...",
    action="update",
    career_page_url="https://jobs.ashbyhq.com/company",  # ATS as primary
    alternative_sources=["https://careers.company.com", "https://company.com/careers"]
)
```

Move company to **needs_discovery** list.

## Phase 3: Batch Discovery

Process **needs_discovery** companies in **batches of 4** (scraper concurrency limit).

For each batch:
1. Call `discover_jobs(company_id)` for each company (up to 4)
2. **Wait 60 seconds** for the scraper to process
3. Call `get_company_jobs(company_id)` for each to collect results
4. Print: `[Batch N/total] CompanyA (5 jobs), CompanyB (3 jobs), CompanyC (0 jobs)`

Continue until all companies are processed.

**CRITICAL - Timing Expectations:**
| Company Type | Expected Time |
|--------------|---------------|
| ATS (Greenhouse, Lever, Ashby) | 5-15 seconds |
| Custom career page (small) | 30-60 seconds |
| Custom career page (large, 50+ jobs) | 2-5 minutes |
| Custom career page with pagination | 5-20 minutes |

**If no jobs appear after 60 seconds**: The scraper is still working. **DO NOT retrigger discovery.** Move on to the next batch and check back at the end. Retriggering will hit the 24-hour cooldown and waste the scrape that's already in progress.

## Phase 4: Match & Track

Process ALL tracked companies (both freshly discovered and already-fresh) to find matching jobs.

For each company, review jobs from `get_company_jobs`:

1. **Compare each job** against the user's profile:
   - Does the job title match any target roles?
   - Does the seniority level align?
   - Does the remote policy match remote preference?
   - Is the location compatible with location preferences?

2. **If the job matches**: Call `update_job(job_id, action="track")` to track it
   - Print: `[N/total] Job Title @ Company — Tracked (match: role + remote)`

3. **If the job doesn't match**: Skip silently

4. **If the job is already tracked**: Skip it

## Summary

Print a summary table:

| # | Company | Jobs Found | Jobs Tracked | Status |
|---|---------|-----------|--------------|--------|
| 1 | Linear  | 8         | 3            | Discovered + matched |
| 2 | Stripe  | 12        | 0            | Fresh — no new matches |
| 3 | Figma   | 0         | 0            | Discovered — no jobs found |

**Totals:** X companies scanned, Y total jobs found, Z jobs tracked

## Execution Guidelines

- **Confirm career pages**: When finding NEW career pages (Phase 2), ask user to confirm the URLs before saving. This prevents wasting discovery attempts on wrong URLs.
- **Autonomous for matching**: Once career pages are set, process ALL companies and jobs without stopping. Never ask for per-item approval during matching.
- **Batch strictly**: Never call `discover_jobs` for more than 4 companies before waiting. Hard concurrency limit.
- **Wait for results**: After each batch, wait 60 seconds. If no jobs yet, they're still processing — move on and check back at the end.
- **Never retrigger**: If `get_company_jobs` returns 0 jobs after triggering discovery, the scraper is still working. Do NOT call `discover_jobs` again — just move on. You can check results later.
- **Status updates**: Print one line per batch during discovery, one line per tracked job during matching.
- **Resilient**: If discovery fails for a company or a job tracking call fails, log it and continue.
- **Skip already-tracked jobs**: Don't re-track jobs already in the user's pipeline.
- **Summary table**: Always end with a formatted results table and totals.

## DO NOT

- **DO NOT retrigger `discover_jobs`** for a company you just triggered — even if no jobs appear yet. The scraper runs async and large companies take minutes, not seconds. Retriggering wastes the in-progress scrape and hits the 24-hour cooldown.
- **DO NOT use WebFetch** to read careers page content or extract jobs
- **DO NOT call save_extracted_jobs** — the scraper saves jobs automatically via webhook
- **DO NOT poll repeatedly** if no jobs appear — large companies take time, move on and check back later

**WebSearch is OK** for finding career page URLs, but **not** for extracting job listings.
