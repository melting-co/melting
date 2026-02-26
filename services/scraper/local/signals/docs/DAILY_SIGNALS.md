# Daily Signals Workflow

> **Primary docs:** See `.claude/skills/signals/SKILL.md` or use `/signals` in Claude Code.

## Quick Start

```bash
cd /Users/daviscohen/projects/melting
set -a && source .env && set +a
source venv/bin/activate
cd services/scraper

# Always dry-run first
python -m local.signals.daily_workflow --dry-run

# After reviewing, upload to production
python -m local.signals.daily_workflow
```

## Common Commands

```bash
# Check status (cache stats, pending signals, etc.)
python -m local.signals.daily_workflow --status

# Sync company cache from production
python -m local.signals.daily_workflow --sync-companies

# Run specific sources only
python -m local.signals.daily_workflow --source techcrunch --source a16z --dry-run

# Show unlinked signals (no company match)
python -m local.signals.daily_workflow --unlinked

# Upload previously resolved signals
python -m local.signals.daily_workflow --upload-resolved

# Debug with visible browser
python -m local.signals.daily_workflow --no-headless --source builtin_nyc --dry-run
```

## Available Sources

| Source | Type | Notes |
|--------|------|-------|
| `yc` | Hiring | Work at a Startup (requires YC_EMAIL/YC_PASSWORD) |
| `a16z` | Hiring | A16Z portfolio jobs |
| `techcrunch` | Funding | TechCrunch RSS feed |
| `venturefizz` | Hiring | Boston/Northeast focus |
| `startups_gallery` | Both | Funding + hiring |
| `welcometothejungle` | Hiring | EU companies (Algolia API) |
| `builtin_*` | Both | Regional: nyc, sf, chicago, boston, la, austin, seattle, colorado |

## Data Flow

```
Scrape → Filter URLs → Resolve → Store → Deduplicate → Upload
```

1. **Scrape** each source for new signals
2. **Filter** URLs already processed (state tracking)
3. **Resolve** company names to IDs via local cache or Apollo
4. **Store** in `storage/resolved/` for review
5. **Deduplicate** before upload:
   - Filter signals already in `storage/uploaded/` (historical)
   - Merge same-company signals from different sources (cross-source)
6. **Upload** to production with company data

## Environment Variables

Required in `.env`:
- `PRODUCTION_URL` - Backend URL
- `SCRAPER_WEBHOOK_SECRET` - Internal API auth
- `APOLLO_API_KEY` - For new company resolution

Optional:
- `YC_EMAIL` / `YC_PASSWORD` - Enables YC scraper

## Output

Signals stored in: `storage/resolved/{date}_{source}.json`

After upload, moved to: `storage/uploaded/{date}_{source}.json`
