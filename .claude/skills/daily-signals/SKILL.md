---
name: daily-signals
description: Run daily signal scraping workflow. Use to scrape all configured sources in parallel.
---

# Daily Signals

Orchestrate daily signal scraping across all configured sources.

## Usage

```
/daily-signals                          # All sources (15 total)
/daily-signals --source builtin_nyc     # Single source
/daily-signals --type news              # Only news sources (3)
/daily-signals --type hiring            # Only hiring sources (12)
```

## Workflow

### Step 1: Parse Arguments

Parse the user's arguments to determine which sources to run:

- **No arguments:** Run all sources
- `--source <name>`: Run a single source (must match a Source Registry key)
- `--type news`: Run only news sources
- `--type hiring`: Run only hiring sources

### Step 2: Spawn Sub-Agents

For each source, use the Task tool to spawn a parallel agent:

**For news sources:**
```
Task(
    description="scrape <source_id> news signals",
    prompt="/scrape-news-signals <url>",
    subagent_type="general-purpose"
)
```

**For hiring sources:**
```
Task(
    description="scrape <source_id> hiring signals",
    prompt="/scrape-hiring-signals <url>",
    subagent_type="general-purpose"
)
```

Launch all agents in a single message to maximize parallelism. Independent sources should all be spawned together.

### Step 3: Collect Results

Wait for all agents to complete. Each agent returns a summary with:
- Articles/companies found
- Signals saved
- Duplicates skipped
- Signals resolved
- Signals unresolved

### Step 4: Aggregate and Report

Combine results from all agents into a final summary:

```
## Daily Signals Summary

Date: 2026-03-02
Sources: 15 (3 news, 12 hiring)

### News Sources
| Source | Found | Created | Skipped | Unresolved | Status |
|--------|-------|---------|---------|------------|--------|
| techcrunch | 8 | 6 | 2 | 0 | OK |
| builtin_nyc | 5 | 4 | 1 | 1 | OK |
| startups_gallery | 3 | 3 | 0 | 0 | OK |

### Hiring Sources
| Source | Companies | New Jobs | Signals | Skipped | Status |
|--------|-----------|----------|---------|---------|--------|
| builtin_nyc | 25 | 47 | 12 | 3 | OK |
| builtin_sf | 30 | 52 | 15 | 2 | OK |
| ... | | | | | |
| yc | 0 | 0 | 0 | 0 | SKIP (no auth) |

### Totals
- Total signals created: 82
- Total duplicates skipped: 14
- Total unresolved: 3
- Failed sources: 0
```

If any sources failed, list the errors:
```
### Errors
- yc: YC_EMAIL/YC_PASSWORD not configured
- startups_gallery: Timeout after 3 retries
```

## Source Registry

### News Sources (3)

| Source ID | URL | Type |
|-----------|-----|------|
| `techcrunch` | `https://techcrunch.com/category/fundraising/feed/` | news |
| `builtin_nyc` | `https://www.builtinnyc.com/articles` | news |
| `startups_gallery` | `https://startups.gallery/news` | news |

### Hiring Sources (12)

| Source ID | URL | Type |
|-----------|-----|------|
| `builtin_nyc` | `https://www.builtinnyc.com/jobs` | hiring |
| `builtin_sf` | `https://www.builtinsf.com/jobs` | hiring |
| `builtin_boston` | `https://www.builtinboston.com/jobs` | hiring |
| `builtin_chicago` | `https://www.builtinchicago.com/jobs` | hiring |
| `builtin_la` | `https://www.builtinla.com/jobs` | hiring |
| `builtin_austin` | `https://www.builtinaustin.com/jobs` | hiring |
| `builtin_seattle` | `https://www.builtinseattle.com/jobs` | hiring |
| `builtin_colorado` | `https://www.builtincolorado.com/jobs` | hiring |
| `startups_gallery` | `https://startups.gallery/jobs` | hiring |
| `venturefizz` | `https://venturefizz.com/jobs/?filter-featured=1` | hiring |
| `welcometothejungle` | Algolia API (`wttj_jobs_production_en`) | hiring |
| `yc` | `https://www.workatastartup.com/companies` | hiring |

## Parallel Execution Strategy

Spawn all agents at once using multiple Task tool calls in a single message. Each source is independent — one failing does not block others.

Example for `--type news`:
```
[Task: "scrape techcrunch news", "/scrape-news-signals https://techcrunch.com/category/fundraising/feed/"]
[Task: "scrape builtin_nyc news", "/scrape-news-signals https://www.builtinnyc.com/articles"]
[Task: "scrape startups_gallery news", "/scrape-news-signals https://startups.gallery/news"]
```

## Checking Pending Signals

After all sources complete, check for unresolved signals:

```
get_pending_signals(unresolved_only=True)
```

If any exist, report them and suggest manual resolution:
```
### Pending Signals (need manual linking)
Use resolve_pending_signal to link these to companies:
- [pending_id_1] "Mystery Corp raises $10M" from techcrunch
- [pending_id_2] "Unknown Inc is hiring" from builtin_nyc
```
