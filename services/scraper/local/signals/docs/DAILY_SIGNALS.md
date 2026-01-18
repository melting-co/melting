# Daily Signals Pipeline

## Quick Start

```bash
cd services/scraper

# Full pipeline to PRODUCTION: scrape → upload → process
PRODUCTION_URL=https://melting.live SCRAPER_WEBHOOK_SECRET=eb9c7b1f7c5371858e98734ae360ad3cc7ddc000c89b5b7170ac7f98be156af6 python -m local.signals.pipeline --process --days 7
```

## Common Commands

```bash
# Scrape only (no upload) - useful for testing
python -m local.signals.pipeline --scrape-only --days 7

# Upload to LOCAL dev server
PRODUCTION_URL=http://localhost:8000 SCRAPER_WEBHOOK_SECRET=dev-webhook-secret python -m local.signals.pipeline --upload-only

# Upload to PRODUCTION
PRODUCTION_URL=https://melting.live SCRAPER_WEBHOOK_SECRET=eb9c7b1f7c5371858e98734ae360ad3cc7ddc000c89b5b7170ac7f98be156af6 python -m local.signals.pipeline --upload-only

# Single source
python -m local.signals.pipeline --source techcrunch --scrape-only

# Debug mode (visible browser)
python -m local.signals.pipeline --no-headless --scrape-only
```

## Available Sources

- `startups_gallery` - Funding + hiring from startups.gallery
- `techcrunch` - Funding from TechCrunch RSS
- `builtin_nyc` - Funding + hiring from BuiltIn NYC
- `venturefizz` - Hiring from VentureFizz

## Output

Scraped signals saved to: `local/signals/output/YYYY-MM-DD_signals.json`
