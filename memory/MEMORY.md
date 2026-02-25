# Melting Project Memory

## Architecture
Routes → Managers → DAOs (never skip layers). See CLAUDE.md.

## Hook Rules (enforced automatically)
- No `# ===` section dividers in new code (check_verbose_comments.py)
- No `dict.get(key, default)` fallbacks — use `dict[key]` (check_fallback_patterns.py)
- No `except: pass` — log or raise
- When editing existing files with `# ===` dividers, don't include them in `new_string` — match a smaller region to avoid re-introducing them as "new" lines

## Daily Signal Workflow (implemented 2026-02-24)
New orchestration layer on top of existing scrapers. Files created:

| File | Purpose |
|------|---------|
| `services/scraper/local/signals/state_manager.py` | Per-source JSON state (seen URLs, 90-day pruning) |
| `services/scraper/local/signals/company_resolver.py` | HTTP client for /api/internal/companies/resolve |
| `services/scraper/local/signals/daily_workflow.py` | Orchestrator + argparse CLI |
| `services/scraper/local/signals/tests/` | 51 unit tests (pytest + respx) |

Backend changes:
- `src/melting/core/company_manager.py` — added `ResolveResult` dataclass + `resolve_company(domain, name)`
- `src/melting/api/routes/internal.py` — added `POST /companies/resolve` + `company_id` field on `SignalPayload`
- `src/melting/core/dao/signals_dao.py` — `bulk_insert_signals` sets `company_id` + `processed_at` when pre-linked

## Scraper Test Setup
Tests in `services/scraper/local/signals/tests/` use the scraper's own venv:
`services/scraper/venv/bin/python3 -m pytest local/signals/tests/ --asyncio-mode=auto`
Needs: `pytest`, `pytest-asyncio`, `respx` (all installed in scraper venv).

## Key Patterns
- `company_manager.create(domain)` — gets existing or creates via Apollo
- `signals_dao.bulk_insert_signals` — deduplicates on (source, source_url)
- `_verify_webhook_secret(authorization)` — used in all internal route handlers
- `@handle_exceptions` decorator on all routes converts exceptions to HTTP responses
