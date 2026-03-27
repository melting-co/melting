# Melting

Job search automation platform. FastAPI + PostgreSQL backend, React frontend, MCP server, Chrome extension, scraper service.

## Workflow Orchestration

### Rule 1. Plan Before Code

- Enter plan mode for NON-trivial tasks (3+ files or architectural decisions)
- Use `/brainstorm` for open-ended problems — discuss, explore codebase, evaluate
- Use `/spec-driven-dev` for structured planning — requirements → design → tasks
- Use plan mode for verification steps, not just building
- One task per subagent for focused execution

### Rule 2. Subagent Strategy

- Use subagents liberally to keep main context window clean
- Offload research, exploration, and parallel analysis to subagents
- Main agent orchestrates — reads specs, delegates tasks, reviews results
- `/save-history` at ~70% context to preserve session state
- One task per subagent for focused execution
- Custom agents in `.claude/agents/`:
  - **spec-loader** — resuming work? Delegate to this instead of reading all spec files yourself
  - **pre-commit-reviewer** — run before committing to catch anti-patterns hooks miss
  - **pr-writer** — delegate PR description writing from specs + diff

### Rule 3. TDD Always

- Read `agent_docs/code-quality.md` before writing any code — it has the anti-patterns that cause bugs
- Write tests first (`/tdd`), then implement, then refactor
- After correction from the user: update `specs/{issue}/tasks.md` with the pattern
- Materially iterate on these lessons until failure rate drops
- Run tests, check logs, demonstrate correctness

### Rule 4. Verification Before Move

- Never mark a task complete without proving it works
- Understand behavior and error cases before calling it done
- Run tests, check logs, demonstrate correctness
- `/qa` at the end — walk through acceptance criteria from requirements.md

### Rule 5. Bounded Elegance

- Pause and ask "is there a more elegant way?"
- If a fix feels hacky, "knowing what I know now, implement the elegant solution"
- But do NOT over-engineer. Refactor only if the code demands it
- Log deviations from spec with `/deviation`

### Rule 6. Bug Reporting

- When given a bug report, just fix it. Don't ask for hand-holding
- Root cause → fix → verify. Check existing tests, add missing coverage
- Use `/fix` to debug and fix specific bugs
- Go to failing CI tests without being told how

### Rule 7. Task Preparation

- Write `specs/{issue}/tasks.md` with checklists before starting implementation
- Notify Planning — use `/review-requirements` and `/review-design` before building
- Set up context: read relevant agent docs, check existing patterns
- Update docs (`/update-docs`) after every code change

### Rule 8. Context Discipline

- **explicitChunks**: High-level summary at each step
- **captureDecisions**: Log why, not just what
- **storeSpecs**: Everything lives in `specs/{issue}/`
- **saveSessions**: Save to `specs/{issue}/sessions/` after progress
- **cleanWindow**: Subagents for research, main agent for orchestration

## Workflow Pipeline

```
/new-issue → /brainstorm → /synthesize → /review-requirements
  → /spec-driven-dev (design + tasks) → /review-design
  → implement with /tdd → /deviation as needed
  → /qa → /update-docs
```

## Simplicity First

Make every change as simple as possible. Inspect minimal code.

- **No temporary fixes.** Senior developer standards.
- **No over-abstraction.** Three similar lines > premature helper.
- **No speculative code.** Build for current requirements only.

## Architecture

```
React Frontend → FastAPI Backend → PostgreSQL
                      │
        ┌─────────────┼─────────────┐
        MCP Server   Scraper(GCE)  Chrome Extension
```

**Backend layers:** Routes → Managers → DAOs → PostgreSQL (never skip layers)
**Cross-domain side effects:** Managers emit typed events via `core/events.py` → handlers in `core/event_subscriptions.py` (e.g., task creation). Do NOT import `task_manager` from other managers.

| System | Location | Purpose |
|--------|----------|---------|
| Backend API | `src/melting/api/` | FastAPI routes, REST endpoints |
| Core Logic | `src/melting/core/` | Managers, DAOs, business logic |
| MCP Server | `src/melting/mcp_server/` | Claude tools for job search |
| Scraper | `services/scraper-v2/` | Job discovery, GCE VM |
| Extension | `extension/` | Chrome extension, auto-apply |
| Frontend | `frontend/` | React + TypeScript UI |

## Core Principles

1. **Fail fast** — No fallbacks, no silent defaults
2. **No exception swallowing** — Convert to Exceptions!
3. **Async everywhere** — All I/O is async
4. **Verify before coding** — Check methods exist before calling

## Anti-Patterns

**Hooks block these** (won't even let you commit):
```python
from melting.core.dao.companies_dao import companies_dao  # ❌ Routes importing DAOs
value = config.get('key', 'default')                      # ❌ Fallback defaults
except Exception: pass                                     # ❌ Exception swallowing
f"SELECT * FROM users WHERE id = '{user_id}'"             # ❌ SQL injection
```

**You must catch these yourself** (hooks can't detect them):
```python
# ❌ Error dicts instead of exceptions
return {"error": "something failed"}       # WRONG — raise an exception
return {"status": "failed", "msg": "..."}  # WRONG — raise an exception

# ❌ Fallback return values that mask failures
except Exception:
    return {}       # Caller thinks it worked
    return None     # Caller gets silent None
    return []       # Caller gets empty list, no error

# ❌ isinstance/hasattr with else fallbacks
if isinstance(config, dict):
    return config['value']
else:
    return config   # Masks wrong type — just use config['value']

# ❌ Multiple key attempts
value = data.get('id') or data.get('_id') or data.get('ID')  # Pick ONE key

# ❌ Business logic in routes — always delegate to managers
```

Full anti-pattern reference with examples: `agent_docs/code-quality.md`

## Logging

Always use `app_logger` from `melting.infra.logging`. Logs write to `logs/server.log` (dev) and `logs/test_server.log` (tests).

## Response Pattern

All routes use `@handle_exceptions` — exceptions auto-convert to HTTP responses:

```python
@router.get("/{id}")
@handle_exceptions
async def get_item(id: str, user_id: str = Depends(get_current_user_id)):
    return ResponseHandler.success(await manager.get(id))
```

## Documentation

Detailed docs live in `agent_docs/`. **Only read the doc you need** — do not read all of them.

| Doc | When to Read |
|-----|--------------|
| `agent_docs/architecture.md` | Starting new work, understanding system layout |
| `agent_docs/moving_pieces.md` | Need to understand full system (all services, integrations) |
| `agent_docs/database.md` | Writing DAOs, migrations, schema changes |
| `agent_docs/api.md` | Creating/modifying routes, response contracts |
| `agent_docs/backend-patterns.md` | Writing backend code (DAO, Manager, Route patterns) |
| `agent_docs/testing.md` | Writing or debugging tests |
| `agent_docs/mcp-extension.md` | MCP server, Chrome extension, auto-apply |
| `agent_docs/document-generation.md` | Tailored resumes, cover letters, PDF rendering |
| `agent_docs/code-quality.md` | **Read before writing any code.** Anti-patterns, layer rules, fail-fast patterns |

**Key files:** Schema source of truth is `scripts/create_database.sql`. Test runner is `./tests/run_tests.sh`.

## Skills Reference

| Skill | Purpose |
|-------|---------|
| **Workflow** | |
| `/new-issue` | Create spec folder for issue |
| `/brainstorm` | Conversational brainstorming (discussion → exploration → evaluation) |
| `/synthesize` | Convert brainstorm chunks to requirements.md |
| `/review-requirements` | User walkthrough of requirements.md |
| `/spec-driven-dev` | Requirements → Design → Tasks |
| `/review-design` | User walkthrough of design.md |
| `/deviation` | Log implementation deviations from spec |
| `/qa` | Post-implementation validation against acceptance criteria |
| **Implementation** | |
| `/tdd` | Test-driven development |
| `/fix` | Debug and fix specific bugs |
| `/debugging` | Debug errors, check logs |
| `/refactoring` | Refactoring techniques |
| **Patterns** | |
| `/api-endpoints` | FastAPI route patterns |
| `/dao-patterns` | Database access patterns |
| `/exception-handling` | Which exception to use |
| **Infrastructure** | |
| `/migrations` | Database schema changes |
| `/database-changes` | Schema change workflow |
| `/gcp-debugging` | Debug Cloud Run, Cloud SQL |
| `/scraper-service` | Work on scraper microservice |
| `/content-cms` | Edit changelog, blog content |
| `/progress-logging` | Session progress tracking |

## Shell

**Always activate venv from the project root before running anything:**

```bash
source venv/bin/activate                # NOT .venv — it's venv/
./scripts/run_dev_server.sh             # Start dev server
./tests/run_tests.sh                    # Run all tests
./tests/run_tests.sh --test test_name   # Specific test
tail -100 logs/server.log               # Check logs
```

Run all commands from the project root. If you need to work in a subdirectory, `cd` there after activating, then `cd` back.

## Current Work

Check `specs/` for active work. Read `specs/{issue}/sessions/` for context.