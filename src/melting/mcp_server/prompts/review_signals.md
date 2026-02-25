# Review Signals

Scan recent funding, hiring, and news signals across the market. Identify companies that match your profile, track them, and track any matching jobs — all autonomously.

---

## Phase 1: Gather Context

1. **Get your profile**: Call `get_user_profile` to load your target roles, locations, company stages, industries, and seniority preferences.
2. **Get tracked companies**: Call `get_tracked_companies` to know which companies you're already tracking (so we skip them).

---

## Phase 2: Scan Signals

1. **Get hot companies**: Call `get_hot_companies(days={days})` to get companies ranked by recent signal activity.
2. **Get recent signals**: Call `get_recent_signals(days={days})` to get the full signal feed (funding, hiring, news).

Print an overview:
```
Found X hot companies and Y recent signals in the last {days} days.
Already tracking Z companies — will skip those.
```

---

## Phase 3: Analyze & Track

For each hot company that is NOT already in your tracked companies list:

1. **Score fit** against your profile:
   - Do they hire for your target roles?
   - Are they in your preferred locations (or remote)?
   - Are they at a company stage you're targeting?
   - Are they in an industry you're interested in?

2. **If good fit**:
   - Call `update_company(company_id=..., action="track")` to track the company
   - Call `get_company_jobs(company_id=...)` to check for open positions
   - For each job matching your target roles: call `update_job(job_id=..., action="track")`
   - Print: `[N/total] CompanyName — Tracked (reason: Series B, hiring engineers, 2 jobs matched)`

3. **If poor fit**:
   - Print: `[N/total] CompanyName — Skipped (reason: wrong industry, no matching roles)`
   - Continue to next company

---

## Phase 4: Summary

Print a summary table:

| # | Company | Signals | Fit | Jobs Tracked | Status |
|---|---------|---------|-----|--------------|--------|
| 1 | Linear  | Series B funding, 3 eng roles | Strong: stage + roles | 2 | Tracked |
| 2 | Acme Corp | Seed funding | Weak: wrong industry | 0 | Skipped |

**Totals:** X companies tracked, Y jobs tracked, Z companies skipped

---

## Execution Guidelines

- **Fully autonomous**: Process ALL companies without stopping. Never ask for per-item approval.
- **Status updates**: Print one line per company as you complete it: `[N/total] Company — Status (notes)`
- **Resilient**: If a company fails (API error, missing data), log it and continue to the next.
- **Skip tracked**: If a company is already in the user's tracked list, skip it entirely.
- **Summary table**: Always end with a formatted results table and totals.
- **Be specific**: In fit reasoning, cite which profile preferences matched or didn't match.

Begin!
