---
name: signals
description: Auto-enrich company domains for scraped signals to achieve 100% link rate. Use after a scraper run when signals have low link rates, or when asked to enrich/link signals.
---

# Signals Enrichment

STARTER_CHARACTER = 🔗

## Overview

After a scraper run, signals often have empty `company_domain` fields, causing low link rates (typically 6–15%). This skill enriches every signal with the company's domain so `process_signals()` can match 100% by domain.

## Why Signals Go Unlinked

`signals_manager._process_single_signal()` only matches signals to **existing** companies:
1. Match by `company_domain` (exact domain in DB) — only works if domain is set AND company exists
2. Match by `company_name` (name match in DB) — only works if company already in DB

Most scraped signals have `company_domain=""` and the company isn't in the DB → stays unlinked.

## The Complete Fix: Two Parts

### Part 1: Backend — Auto-Create Companies by Domain (one-time)

Modify `src/melting/core/signals_manager.py` → `_process_single_signal()`:

When a signal has a `company_domain` but no company exists in DB for that domain, auto-create it via Apollo enrichment.

**Current code** (in `_process_single_signal`):
```python
# Step 1: Try to find by domain
if company_domain:
    company = await companies_dao.get_by_domain(company_domain)
    if company:
        company_id = company.id
```

**Change to**:
```python
# Step 1: Try to find by domain — create with Apollo if not found
if company_domain:
    company = await companies_dao.get_by_domain(company_domain)
    if not company:
        from melting.core.company_manager import company_manager
        try:
            company = await company_manager.create(company_domain)
            app_logger.info(
                f"Auto-created company for domain {company_domain}: {company.name}"
            )
        except Exception as e:
            app_logger.warning(
                f"Could not auto-create company for domain {company_domain}: {e}"
            )
    if company:
        company_id = company.id
```

This is the only backend change needed. `company_manager.create(domain)` already handles:
- DB lookup (no-op if company exists)
- Apollo enrichment (name, industry, headcount, etc.)
- Company creation

### Part 2: Pre-Upload Domain Enrichment

Before uploading a scraped batch, use `WebSearch` to find `company_domain` for each company.

**Workflow** (run after scraping, before upload):

1. Read the latest signals file: `services/scraper/local/signals/output/YYYY-MM-DD_signals.json`
2. Collect all unique company names where `company_domain` is empty or `""`
3. For each company name, run `WebSearch`:
   - Query: `"{company_name}" company official website`
   - Extract the bare domain (e.g. `acme.com`, strip `https://www.`)
4. Patch `company_domain` in every matching signal dict
5. Save updated signals JSON
6. Upload: `venv/bin/python3 -m local.signals.pipeline --source {name} --upload-only`
7. Process: `venv/bin/python3 -m local.signals.pipeline --source {name} --process-only`
8. Report final link rate from `output/YYYY-MM-DD_results.json`

## Full Session Workflow

When user invokes `/signals [optional: source name or signals file path]`:

1. **Check the backend** — verify Part 1 change is in `signals_manager._process_single_signal()`. If not present, apply it first.

2. **Load signals** — find the most recent `output/YYYY-MM-DD_signals.json` (or the file the user specified).

3. **Identify enrichment targets** — filter signals where `company_domain` is empty.

4. **Batch domain lookup** — for each unique company name:
   - `WebSearch`: `"{company_name}" official website`
   - Extract domain from the top result's URL
   - Skip if company is ambiguous or not found (log it)

5. **Patch and save** — update `company_domain` in the signals JSON.

6. **Upload + process**:
   ```bash
   cd services/scraper
   venv/bin/python3 -m local.signals.pipeline --source {name} --upload-only
   venv/bin/python3 -m local.signals.pipeline --source {name} --process-only
   ```
   Or if signals are already uploaded, only run `--process-only`.

7. **Report** — show final linked / total count. Target: ≥95% link rate.

## Domain Extraction Rules

When extracting a domain from web search results:
- Strip `https://`, `http://`, and `www.` prefix
- Use only the root domain: `acme.com` not `acme.com/about`
- For companies with multiple TLDs, prefer `.com` > `.io` > `.co` > others
- Web3/crypto companies often use `.io` (e.g., `uniswap.io`) — verify it's the official site
- If the company name is a well-known brand (Binance, Coinbase), domain is obvious — skip search

## Handling Already-Uploaded Signals

If signals are already in the DB but unlinked (company_id IS NULL), re-uploading won't work — they'll be blocked as duplicates by `ON CONFLICT (source, source_url) DO NOTHING`.

Options:
1. Re-trigger processing after Part 1 is deployed:
   ```bash
   venv/bin/python3 -m local.signals.pipeline --source {name} --process-only
   ```
   This will now auto-create companies by domain for any signal that has `company_domain` set.

2. If signals have empty domains (were uploaded before enrichment), you must either:
   - Update `company_domain` directly in DB for those signal rows
   - Or accept they'll be re-enriched when the scraper runs again next day (dedup hash changes when job set changes)

## Key Files

| File | Purpose |
|------|---------|
| `src/melting/core/signals_manager.py` | Backend: modify `_process_single_signal()` |
| `src/melting/core/company_manager.py` | `create(domain)` — Apollo enrichment |
| `services/scraper/local/signals/output/` | Scraped signal JSON files |
| `services/scraper/local/signals/pipeline.py` | Pipeline CLI |

## Success Criteria

- Part 1 change is deployed to production
- All signals in the batch have `company_domain` populated before upload
- `linked / processed` rate is ≥ 95% after processing
- Companies auto-created in DB appear with Apollo data (name, industry, headcount)
