# Discover New Jobs

Sweep all your tracked companies for new job listings. Triggers discovery for stale companies in batches of 4, then matches new jobs against your profile and tracks them autonomously.

---

## Phase 1: Gather Context

1. **Get your profile**: Call `get_user_profile` to load your target roles, seniority, remote preference, and locations.
2. **Get tracked companies**: Call `get_tracked_companies` to get your full company list.

---

## Phase 2: Categorize Companies

For each tracked company, call `get_company(company_id)` and `get_company_jobs(company_id)`:

| Condition | Category | Action |
|-----------|----------|--------|
| No `career_page_url` | **needs_source** | Find career pages first (Phase 3) |
| `last_discovered_at` > 30 days | **needs_refresh** | Re-search career pages, URLs may have changed (Phase 3) |
| `last_discovered_at` > 24 hours | **needs_discovery** | Ready for discovery (Phase 4) |
| `last_discovered_at` < 24 hours | **fresh** | Skip to matching (Phase 5) |

Print:
```
Checked N tracked companies: X need career page search, Y need discovery, Z are fresh.
```

---

## Phase 3: Find Career Pages

For companies with no `career_page_url` OR `last_discovered_at` > 30 days:

1. **WebSearch**: `"{company_name} careers"` or `"{company_name} jobs"`
2. **Pick best URL** — prefer ATS URLs:
   - `boards.greenhouse.io/{slug}` → set as `career_page_url`
   - `jobs.lever.co/{slug}` → set as `career_page_url`
   - `jobs.ashbyhq.com/{slug}` → set as `career_page_url`
   - `*.myworkdayjobs.com/{site}` → set as `career_page_url`
   - `welcometothejungle.com/en/companies/{slug}` → set as `career_page_url`
   - `{domain}/careers` → set as `alternative_sources`
3. **Save URLs**:
   ```
   update_company(company_id=..., action="update", career_page_url="...", alternative_sources=["..."])
   ```
4. Move company to **needs_discovery** list

---

## Phase 4: Batch Discovery

Process **needs_discovery** companies in **batches of 4** (scraper concurrency limit).

For each batch:
1. Call `discover_jobs(company_id=...)` for each company (up to 4)
2. **Wait 30 seconds** for the scraper to process
3. Call `get_company_jobs(company_id=...)` for each to collect results
4. Print: `[Batch N/total] CompanyA (5 jobs), CompanyB (3 jobs), CompanyC (0 jobs)`

Continue until all companies are processed.

**Timing**: If no jobs appear after 30 seconds, they may still be processing. Large companies can take 10-20 minutes. Move on and check back later rather than polling.

---

## Phase 5: Match & Track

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

## Phase 6: Summary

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
- **Wait for results**: After each batch, wait 30 seconds. If no jobs yet, they're still processing — check back later.
- **Status updates**: Print one line per batch during discovery, one line per tracked job during matching.
- **Resilient**: If discovery fails for a company or a job tracking call fails, log it and continue.
- **Skip already-tracked jobs**: Don't re-track jobs that are already in the user's pipeline.
- **Summary table**: Always end with a formatted results table and totals.

---

## DO NOT

- **DO NOT use WebFetch** to read careers page content or extract jobs
- **DO NOT call save_extracted_jobs** — the scraper saves jobs automatically via webhook
- **DO NOT poll repeatedly** if no jobs appear — large companies take time, move on and check back later

**WebSearch is OK** for finding career page URLs, but **not** for extracting job listings.

Begin!
