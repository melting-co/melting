---
name: scrape-news-signals
description: Extract funding signals from news sources. Use when scraping funding announcements from tech news sites.
---

# Scrape News Signals

Extract funding and news signals from a source URL.

## Usage

```
/scrape-news-signals <url>
```

Examples:
```
/scrape-news-signals https://techcrunch.com/category/fundraising/feed/
/scrape-news-signals https://www.builtinnyc.com/articles
/scrape-news-signals https://startups.gallery/news
```

## Workflow

### Step 1: EXTRACT

1. Determine the source identifier from the URL (see Source Configuration below)
2. Fetch the page using WebFetch
3. If WebFetch returns empty/JS-placeholder content (less than 200 chars of meaningful text), fall back to Playwright:
   - `mcp__playwright__browser_navigate` to the URL
   - `mcp__playwright__browser_snapshot` to get rendered content
4. Parse page for funding articles. Look for keywords: "raises", "funding", "Series", "$", "million", "round", "backed", "investment"
5. Extract for each article:
   - `company_name` — The company that raised funding
   - `article_url` — Full URL of the source article (this becomes `source_url`)
   - `title` — Article headline
   - `funding_amount` — Dollar amount if visible (e.g., "$50M")
   - `funding_round` — Round type if visible (e.g., "Series B")
   - `investors` — Lead investor or investor list if visible
   - `company_domain` — Extract from article content if available
   - `publication_date` — Article date in YYYY-MM-DD format

**Important:** Extract ALL articles from the page in one pass. Do not fetch individual article pages unless needed for missing data.

### Step 2: SAVE RAW

For each extracted signal, immediately persist to the database:

```
save_raw_signal(
    company_name=<extracted company name>,
    company_domain=<extracted domain or null>,
    category="company_funding",
    signal_type="funding",
    source=<source_identifier>,
    source_url=<article_url>,
    title=<article title>,
    signal_date=<publication_date>,
    data={
        "amount": "$50M",
        "amount_raw": 50000000,
        "round": "Series B",
        "lead_investor": "Sequoia",
        "investors": ["Sequoia", "a16z"]
    }
)
```

Track results:
- `created` → add `pending_signal_id` to resolution list
- `duplicate` → increment `signals_skipped` counter

**Fault tolerance:** All raw data is now persisted. If resolution fails later, signals can be resolved manually via `get_pending_signals`.

### Step 3: RESOLVE COMPANIES

For each pending signal (from Step 2):

1. **Search existing companies:**
   ```
   search_companies(query=<company_name>)
   ```
2. **If found:** Use the existing `company_id`
3. **If not found:**
   - Try to extract domain from the article content or search the web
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
## Signal Scraping Results

Source: builtin_nyc
URL: https://www.builtinnyc.com/articles

| Metric | Count |
|--------|-------|
| Articles found | 12 |
| Signals saved | 10 |
| Duplicates skipped | 2 |
| Companies resolved | 8 |
| Companies created (Apollo) | 1 |
| Signals unresolved | 1 |
```

If there are unresolved signals, list them:
```
### Unresolved Signals
- "Mystery Corp raises $10M" — company not found, needs manual linking
```

## Source Configuration

| Source ID | URL | Fetch Method | Notes |
|-----------|-----|--------------|-------|
| `techcrunch` | `https://techcrunch.com/category/fundraising/feed/` | WebFetch (RSS/XML) | RSS feed, parse XML for articles |
| `builtin_nyc` | `https://www.builtinnyc.com/articles` | WebFetch | Filter for funding-related articles |
| `startups_gallery` | `https://startups.gallery/news` | Playwright | JS-rendered, needs browser |

### Source ID Detection

Determine `source` identifier from URL:
- `techcrunch.com` → `techcrunch`
- `builtinnyc.com` → `builtin_nyc`
- `startups.gallery` → `startups_gallery`

## Error Handling

| Error | Action | Continue? |
|-------|--------|-----------|
| Page fetch timeout | Retry up to 3 times (2s delay) | No (skip source after retries) |
| Page fetch 404/403 | Log and skip source | No |
| Empty page content | Try Playwright fallback | Yes |
| Extraction finds 0 articles | Log warning, report 0 found | Yes |
| `save_raw_signal` fails | Log error, continue to next article | Yes |
| Company resolution fails | Leave signal unresolved | Yes |
| `resolve_pending_signal` fails | Log error, signal stays in pending | Yes |

## Data Extraction Tips

### TechCrunch RSS
- Parse XML `<item>` elements
- Title contains company name and amount (e.g., "Acme raises $50M Series B")
- `<link>` is the article URL
- `<pubDate>` is the publication date

### BuiltIn Articles
- Look for article cards/links on the page
- Filter by funding-related keywords in titles
- Articles may link to external sources — use the BuiltIn article URL as `source_url`

### Startups Gallery
- JS-rendered — must use Playwright
- Look for news items with funding amounts
- Company domains often visible in the listing
