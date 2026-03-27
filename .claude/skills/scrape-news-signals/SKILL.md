---
name: scrape-news-signals
description: Extract funding signals from news sources. Use when scraping funding announcements from tech news sites.
---

# Scrape News Signals

Extract funding and news signals from a source. Uses the local signal scraper (`scripts/scrape_signals.py`) for extraction + DB insertion, then resolves companies.

## Usage

```
/scrape-news-signals <source>
```

Examples:
```
/scrape-news-signals techcrunch
/scrape-news-signals startups_gallery_news
```

## Workflow

### Step 1: SCRAPE

Run the local signal scraper to extract and save pending signals in one step:

```bash
source venv/bin/activate
python scripts/scrape_signals.py --source <source> --days 7
```

This handles:
- Fetching the source (RSS/XML for TechCrunch, Playwright for Startups Gallery)
- Parsing funding announcements (company name, amount, round, investors)
- Deduplicating against existing pending_signals
- Inserting new signals into the prod `pending_signals` table

The script outputs a summary with inserted/skipped counts.

**Dry run first** (optional): Add `--dry-run` to preview signals without saving.

### Step 2: GET PENDING SIGNALS

Retrieve the unresolved pending signals that were just inserted:

```
get_pending_signals(source=<source>, status="pending")
```

### Step 3: RESOLVE COMPANIES

For each pending signal:

1. **Search existing companies:**
   ```
   search_companies(query=<company_name>)
   ```
2. **If found:** Use the existing `company_id`
3. **If not found:**
   - Try to extract domain from `source_url` in signal data or search the web
   - Call `create_company(domain=<company_domain>)` — this triggers Apollo enrichment
   - Use the returned `company_id`
4. **If domain unknown and Apollo fails:** Leave signal unresolved (it stays in `pending_signals` for manual resolution later)

5. **Resolve and promote:**
   ```
   resolve_pending_signal(
       pending_signal_id=<pending_signal_id>,
       company_id=<company_id>,
       resolution_method="search" or "apollo"
   )
   ```
   This promotes the signal to the main `signals` table.

**Resolution methods:**
- `"search"` — Found via `search_companies` (existing company)
- `"apollo"` — Created via `create_company` (new company, Apollo enrichment)
- `"manual"` — Linked by user later

### Step 4: REPORT

Output a summary table:

```
## Funding Signal Results

Source: techcrunch

| Metric | Count |
|--------|-------|
| Signals scraped | 9 |
| Signals saved to pending | 7 |
| Duplicates skipped | 2 |
| Companies resolved | 6 |
| Companies created (Apollo) | 2 |
| Signals unresolved | 1 |
```

If there are unresolved signals:
```
### Unresolved Signals
- "Mystery Corp raises $10M" — company not found, needs manual linking
```

## Available Funding Sources

| Source ID | Method | Notes |
|-----------|--------|-------|
| `techcrunch` | HTTP (RSS/XML) | Parses fundraising feed, extracts amount/round from title |
| `startups_gallery_news` | Playwright | JS-rendered, Load More pagination |

## Source Code

- Scraper framework: `scripts/signal_sources/__init__.py`
- Source modules: `scripts/signal_sources/<source>.py`
- CLI: `scripts/scrape_signals.py`

## Error Handling

| Error | Action | Continue? |
|-------|--------|-----------|
| Script fails (exit 1) | Check error output, fix and re-run | No |
| 0 signals extracted | Log warning, report 0 found | Yes |
| `save_raw_signal` fails | Log error, continue to next article | Yes |
| Company resolution fails | Leave signal unresolved | Yes |
| `resolve_pending_signal` fails | Log error, signal stays in pending | Yes |
