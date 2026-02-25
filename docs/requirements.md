# Daily Signal Workflow — Requirements

> **Version:** 1.0
> **Date:** 2026-02-24
> **Status:** Draft

## Problem Statement

The signals scraper currently runs ad-hoc via manual CLI invocation. This creates gaps in signal coverage and doesn't efficiently identify *new* signals (vs. duplicates already in the database). Additionally, signals are uploaded without company linkage, requiring a separate processing step that often fails to match companies not yet in the system.

We need an automated daily workflow that:
1. Runs reliably on a schedule
2. Tracks what's been seen to surface only *new* signals
3. Pre-creates companies via Apollo so signals arrive pre-linked
4. Focuses on the most reliable, high-value sources

## User Stories

- As a job seeker, I want to see new funding/hiring signals daily so I can reach out to companies at the right moment
- As a job seeker, I want signals pre-linked to companies so I can immediately view company details and track them
- As the system operator, I want automated runs so signals arrive without manual intervention
- As the system operator, I want visibility into which signals are new vs. already processed

## Acceptance Criteria

### State Management
- [ ] Each source has its own state file tracking `seen_urls` and `last_run_at`
- [ ] State persists between runs in `services/scraper/local/signals/state/`
- [ ] New signals are identified by comparing scraped URLs against seen URLs
- [ ] State can be reset per-source or globally via CLI flag

### Company Resolution
- [ ] Before upload, each signal's company is resolved to a `company_id`
- [ ] Resolution checks existing companies by domain first, then by name
- [ ] If company doesn't exist, it's created via Apollo enrichment
- [ ] Signals include `company_id` when uploaded to webhook

### Backend Endpoint
- [ ] New endpoint `POST /api/internal/companies/resolve` accepts `{domain, name}`
- [ ] Returns `{company_id, created: bool, company: {...}}`
- [ ] Uses existing Apollo integration for new company creation
- [ ] Handles cases where domain is empty (name-only resolution)

### Daily Workflow
- [ ] Single CLI entry point: `python -m local.signals.daily_workflow`
- [ ] Scrapes subset of reliable sources: startups_gallery, techcrunch, builtin_* (8 regions), a16z, yc, welcometothejungle
- [ ] Filters to only new signals (not in seen state)
- [ ] Resolves companies before upload
- [ ] Uploads pre-linked signals to webhook
- [ ] Updates state after successful upload

### CLI Options
- [ ] `--dry-run`: Show what would be scraped/uploaded without making changes
- [ ] `--source NAME`: Run specific source only (repeatable)
- [ ] `--reset-state`: Clear seen URLs for specified sources
- [ ] `--verbose`: Detailed logging
- [ ] `--no-headless`: Show browser windows for debugging

### Cron Integration
- [ ] Script can be invoked via cron with no interactive prompts
- [ ] Logs to file for monitoring
- [ ] Exits cleanly with appropriate status codes
- [ ] Example crontab entry in documentation

### Excluded Sources
- [ ] Wellfound excluded (requires Chrome profile, flaky with Cloudflare)
- [ ] VentureFizz, Jobright, JoinRise, TechCareers, GoRails, AuthenticJobs, ITJobPro, HiringCafe excluded (lower value, reliability issues)

## Constraints

- **Local machine only**: Runs on developer's Mac, not GCE
- **Chrome must be closed**: YC scraper needs profile access
- **Network dependent**: Failures should be logged but not crash the workflow
- **Rate limiting**: Respect source rate limits, use existing delays
- **Apollo credits**: Company creation consumes Apollo API credits (acceptable for ~50 new companies/day)

## Open Questions

1. **Retention policy**: How long to keep URLs in `seen_urls`? Options:
   - Forever (safest, prevents re-processing)
   - 90 days (bounded growth, ~10K URLs per source)
   - Rolling window matching scrape lookback

2. **Failure handling**: If one source fails, should the workflow:
   - Continue with other sources (current plan)
   - Abort entirely
   - Retry failed sources at end

3. **Metrics/alerting**: Should we add:
   - Slack notifications for new signals?
   - Error alerting on failures?
   - Dashboard for run history?

4. **YC auth**: Should YC be included given login requirements? Current plan: include with env var auth, skip if credentials missing.
