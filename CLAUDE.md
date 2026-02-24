# Melting

Principal engineer working on Melting, a job search automation platform.

## Architecture Overview

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  React Frontend │────▶│  FastAPI Backend│────▶│   PostgreSQL    │
│   (TypeScript)  │     │     (Python)    │     │                 │
└─────────────────┘     └────────┬────────┘     └─────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        ▼                        ▼                        ▼
┌───────────────┐      ┌─────────────────┐      ┌─────────────────┐
│  MCP Server   │      │ Scraper Service │      │ Chrome Extension│
│ (Claude tools)│      │ (GCE, webhooks) │      │  (auto-apply)   │
└───────────────┘      └─────────────────┘      └─────────────────┘
```

**Backend layers:** Routes → Managers → DAOs → PostgreSQL (never skip layers)

## Key Systems

| System | Location | Purpose |
|--------|----------|---------|
| Backend API | `src/melting/api/` | FastAPI routes, REST endpoints |
| Core Logic | `src/melting/core/` | Managers, DAOs, business logic |
| MCP Server | `src/melting/mcp_server/` | Claude tools for job search |
| Scraper | `services/scraper/` | Job discovery, runs on GCE VM |
| Extension | `extension/` | Chrome extension for auto-apply |
| Frontend | `frontend/` | React + TypeScript UI |

### Scraper Service

Separate microservice on GCE. Communication flow:
1. Backend calls `scraper_client.queue_job(company_id)`
2. Scraper processes (Playwright + LLM extraction)
3. Scraper POSTs results to `/api/internal/webhook/jobs`

### MCP Server

Provides tools for Claude to manage job search:
- Company/job/contact CRUD
- Outreach sequences and email
- Auto-apply via Chrome extension (WebSocket)

### Logging

Always use `app_logger` from `melting.infra.logging`:

```python
from melting.infra.logging import app_logger
app_logger.info(f"Company created: {company_id}")
```

Logs write to `logs/server.log` (dev) and `logs/test_server.log` (tests).

## Quick Reference

| Need | Action |
|------|--------|
| Start new work | `/new-issue {name}` |
| Plan feature | `/spec-driven-dev` |
| Write code | `/tdd` |
| Debug issue | `/debugging` |
| Save context | `/save-history` (at ~70% context) |

## Documentation

Reference docs in `agent_docs/`. Start with `index.md`.

Key docs: `architecture.md`, `moving_pieces.md`, `database.md`, `api.md`, `backend-patterns.md`, `testing.md`, `mcp-extension.md`

## Core Principles

1. **Fail fast** — No fallbacks, no silent defaults
2. **No exception swallowing** — Convert to `SystemOperationException`
3. **Async everywhere** — All I/O is async
4. **Verify before coding** — Check methods exist before calling

## Anti-Patterns (Blocked by Hooks)

```python
# ❌ Routes importing DAOs
from melting.core.dao.companies_dao import companies_dao

# ❌ Fallback defaults
value = config.get('key', 'default')

# ❌ Exception swallowing
except Exception: pass

# ❌ SQL injection
f"SELECT * FROM users WHERE id = '{user_id}'"
```

## Skills

Invoke with `/skill-name`. Located in `.claude/skills/`.

| Skill | Purpose |
|-------|---------|
| `/tdd` | Test-driven development |
| `/fix` | Debug and fix specific bugs |
| `/debugging` | Debug errors, check logs |
| `/spec-driven-dev` | Requirements → Design → Tasks |
| `/new-issue` | Create spec folder for issue |
| `/migrations` | Database schema changes |
| `/database-changes` | Schema change workflow |
| `/gcp-debugging` | Debug Cloud Run, Cloud SQL |
| `/scraper-service` | Work on scraper microservice |
| `/signals` | Enrich signal company domains → 100% link rate |
| `/content-cms` | Edit changelog, blog content |
| `/dao-patterns` | Database access patterns |
| `/api-endpoints` | FastAPI route patterns |
| `/exception-handling` | Which exception to use |
| `/code-quality` | Code quality anti-patterns |
| `/refactoring` | Refactoring techniques |
| `/progress-logging` | Session progress tracking |

## Slash Commands

| Command | Purpose |
|---------|---------|
| `/save-history` | Save session summary to specs/{issue}/sessions/ |
| `/update-docs` | Update documentation after code changes |
| `/review` | Multi-perspective code review |

## Shell
## Shell

```bash
./scripts/run_dev_server.sh             # Start dev server
./tests/run_tests.sh                    # Run all tests
./tests/run_tests.sh --test test_name   # Specific test
tail -100 logs/server.log               # Check logs
```

## Current Work

Check `specs/` for active work. Read `specs/{issue}/sessions/` for context.

## Response Pattern

All routes use `@handle_exceptions` — exceptions auto-convert to HTTP responses:

```python
@router.get("/{id}")
@handle_exceptions
async def get_item(id: str, user_id: str = Depends(get_current_user_id)):
    return ResponseHandler.success(await manager.get(id))
```
