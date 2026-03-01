---
name: melting-discover
description: Sweeps all tracked companies for new job listings using Melting MCP tools. Activates when the user wants to discover new jobs, refresh job listings, or scan their tracked companies for open positions. Triggers discovery for stale companies in batches of 4, waits for scraper results, then matches new jobs against the user's profile and tracks them autonomously. Fully autonomous — processes all companies without stopping.
---

# Discover New Jobs

Sweep all tracked companies for new job listings. Trigger discovery for stale companies, match new jobs against your profile, and track matches — all autonomously.

## Prerequisites

1. Call `get_user_profile` to load target roles, seniority, remote preference, and locations.
2. Call `get_tracked_companies` to get the full company list.

If no tracked companies, tell the user "No tracked companies! Track some companies first." and stop.

## Phase 1: Identify Stale Companies

For each tracked company:

1. Call `get_company_jobs(company_id)` and check the `last_discovered_at` field
2. If `last_discovered_at` is **more than 24 hours ago** (or null/missing) — mark as **stale**, needs discovery
3. If within the last 24 hours — mark as **fresh**, skip discovery but still check for matching jobs in Phase 3

Print:
```
Checked N tracked companies: X need discovery (stale >24h), Y are fresh.
```

## Phase 2: Batch Discovery

Process stale companies in **batches of 4** (scraper concurrency limit).

For each batch:
1. Call `discover_jobs(company_id)` for each company in the batch (up to 4)
2. **Wait 30 seconds** for the scraper to process
3. Call `get_company_jobs(company_id)` for each to collect results
4. Print: `[Batch N/total] CompanyA (5 jobs), CompanyB (3 jobs), CompanyC (0 jobs)`

Continue until all stale companies are processed.

**Important**: You MUST wait 30 seconds between calling `discover_jobs` and calling `get_company_jobs`. The scraper is asynchronous.

## Phase 3: Match & Track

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

- **Fully autonomous**: Process ALL companies and jobs without stopping. Never ask for per-item approval.
- **Batch strictly**: Never call `discover_jobs` for more than 4 companies before waiting. Hard concurrency limit.
- **Wait 30 seconds**: After each batch of `discover_jobs` calls, wait 30 seconds before checking results. Do not skip this.
- **Status updates**: Print one line per batch during discovery, one line per tracked job during matching.
- **Resilient**: If discovery fails for a company or a job tracking call fails, log it and continue.
- **Skip already-tracked jobs**: Don't re-track jobs already in the user's pipeline.
- **Summary table**: Always end with a formatted results table and totals.
