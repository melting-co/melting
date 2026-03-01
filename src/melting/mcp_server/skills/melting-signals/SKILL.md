---
name: melting-signals
description: Scans recent funding, hiring, and news signals to identify companies matching the user's profile using Melting MCP tools. Activates when the user wants to review market signals, find hot companies, scan for funding or hiring activity, or identify new target companies. Tracks matching companies and their relevant jobs autonomously. Fully autonomous — no per-item approval needed.
---

# Review Signals

Scan recent funding, hiring, and news signals. Identify companies matching your profile, track them, and track matching jobs — all autonomously.

## Prerequisites

1. Call `get_user_profile` to load target roles, locations, company stages, industries, and seniority preferences.
2. Call `get_tracked_companies` to know which companies are already tracked (so we skip them).

## Phase 1: Scan Signals

1. Call `get_hot_companies(days=14)` to get companies ranked by recent signal activity
2. Call `get_recent_signals(days=14)` to get the full signal feed (funding, hiring, news)

Print:
```
Found X hot companies and Y recent signals in the last 14 days.
Already tracking Z companies — will skip those.
```

## Phase 2: Analyze & Track

For each hot company NOT already in the tracked companies list:

1. **Score fit** against the profile:
   - Do they hire for the user's target roles?
   - Are they in preferred locations (or remote)?
   - Are they at a company stage the user is targeting?
   - Are they in an industry the user is interested in?

2. **If good fit**:
   - Call `update_company(company_id, action="track")` to track
   - Call `get_company_jobs(company_id)` to check for open positions
   - For each job matching target roles: call `update_job(job_id, action="track")`
   - Print: `[N/total] CompanyName — Tracked (reason: Series B, hiring engineers, 2 jobs matched)`

3. **If poor fit**:
   - Print: `[N/total] CompanyName — Skipped (reason: wrong industry, no matching roles)`

## Summary

Print a summary table:

| # | Company | Signals | Fit | Jobs Tracked | Status |
|---|---------|---------|-----|--------------|--------|
| 1 | Linear  | Series B funding, 3 eng roles | Strong: stage + roles | 2 | Tracked |
| 2 | Acme Corp | Seed funding | Weak: wrong industry | 0 | Skipped |

**Totals:** X companies tracked, Y jobs tracked, Z companies skipped

## Execution Guidelines

- **Fully autonomous**: Process ALL companies without stopping. Never ask for per-item approval.
- **Status updates**: Print one line per company as you complete it.
- **Resilient**: If a company fails (API error, missing data), log it and continue.
- **Skip tracked**: If a company is already in the user's tracked list, skip it entirely.
- **Be specific**: In fit reasoning, cite which profile preferences matched or didn't match.
- **Summary table**: Always end with a formatted results table and totals.
