# Discover New Jobs

Sweep all your tracked companies for new job listings. Triggers discovery for stale companies in batches of 4, then matches new jobs against your profile and tracks them autonomously.

---

## Phase 1: Gather Context

1. **Get your profile**: Call `get_user_profile` to load your target roles, seniority, remote preference, and locations.
2. **Get tracked companies**: Call `get_tracked_companies` to get your full company list.

---

## Phase 2: Identify Stale Companies

For each tracked company:

1. Call `get_company_jobs(company_id=...)` and check the `last_discovered_at` field in the response.
2. If `last_discovered_at` is **more than 24 hours ago** (or null/missing), mark this company as **stale** and needing discovery.
3. If `last_discovered_at` is within the last 24 hours, this company is **fresh** — skip discovery but still check jobs for matching in Phase 4.

Print an overview:
```
Checked N tracked companies: X need discovery (stale >24h), Y are fresh.
```

---

## Phase 3: Batch Discovery

Process stale companies in **batches of 4** (scraper concurrency limit).

**Batch 1** (companies 1-4):
1. Call `discover_jobs(company_id=...)` for each of the first 4 stale companies.
2. **Wait 30 seconds** for the scraper to process.
3. Call `get_company_jobs(company_id=...)` for each of those 4 companies to collect results.
4. Print: `[Batch 1/N] Discovered: CompanyA (5 jobs), CompanyB (3 jobs), CompanyC (0 jobs), CompanyD (2 jobs)`

**Batch 2** (companies 5-8):
1. Call `discover_jobs(company_id=...)` for the next 4 stale companies.
2. **Wait 30 seconds.**
3. Call `get_company_jobs(company_id=...)` for each.
4. Print batch results.

Continue this pattern until all stale companies have been processed.

**Important**: You MUST wait 30 seconds between calling `discover_jobs` and calling `get_company_jobs`. The scraper is asynchronous and needs time to fetch results.

---

## Phase 4: Match & Track

Now process ALL tracked companies (both freshly discovered and already-fresh) to find matching jobs.

For each company, review its jobs from `get_company_jobs`:

1. **Compare each job** against your profile:
   - Does the job title match any of your target roles?
   - Does the seniority level align?
   - Does the remote policy match your remote preference?
   - Is the location compatible with your location preferences?

2. **If the job matches**: Call `update_job(job_id=..., action="track")` to track it.
   - Print: `[N/total] Job Title @ Company — Tracked (match: role + remote)`

3. **If the job doesn't match**: Skip it silently (don't print every non-match).

4. **If the job is already tracked**: Skip it.

---

## Phase 5: Summary

Print a summary table:

| # | Company | Jobs Found | Jobs Tracked | Status |
|---|---------|-----------|--------------|--------|
| 1 | Linear  | 8         | 3            | Discovered + matched |
| 2 | Stripe  | 12        | 0            | Fresh — no new matches |
| 3 | Figma   | 0         | 0            | Discovered — no jobs found |

**Totals:** X companies scanned, Y total jobs found, Z jobs tracked

---

## Execution Guidelines

- **Fully autonomous**: Process ALL companies and jobs without stopping. Never ask for per-item approval.
- **Batch strictly**: Never call `discover_jobs` for more than 4 companies before waiting. This is a hard concurrency limit.
- **Wait 30 seconds**: After each batch of `discover_jobs` calls, wait 30 seconds before checking results. Do not skip this wait.
- **Status updates**: Print one line per batch during discovery, one line per tracked job during matching.
- **Resilient**: If discovery fails for a company or a job tracking call fails, log it and continue.
- **Skip already-tracked jobs**: Don't re-track jobs that are already in the user's pipeline.
- **Summary table**: Always end with a formatted results table and totals.

Begin!
