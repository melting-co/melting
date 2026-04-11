# Melting

Job search automation platform. FastAPI + PostgreSQL backend, React frontend, MCP server, Chrome extension, scraper service.

## Workflow Orchestration

### Rule 1. Plan Before Code

- Enter plan mode for NON-trivial tasks (3+ files or architectural decisions)
- Use `/brainstorm` for open-ended problems — discuss, explore codebase, evaluate
- Use the spec pipeline for structured planning — `/brainstorm` → `/synthesize` → `/design` → `/tasks`
- Use plan mode for verification steps, not just building
- One task per subagent for focused execution

### Rule 2. Subagent Strategy

- Use subagents liberally to keep main context window clean
- Offload research, exploration, and parallel analysis to subagents
- Main agent orchestrates — reads specs, delegates tasks, reviews results
- `/save-history` at ~60% context to preserve session state
- One task per subagent for focused execution
- Save key decisions and rationale — future sessions need the "why", not just the "what"
- Custom agents in `.claude/agents/`:
  - **spec-loader** — resuming work? Delegate to this instead of reading all spec files yourself
  - **scout** — read-only codebase exploration (searches, patterns, context gathering)
  - **researcher** — deep research with web access (library eval, doc reading, approach comparison)
  - **builder** — focused implementation (one task at a time, picks the right skill)
  - **reviewer-spec** — reviews implementation against spec (acceptance criteria, scope creep, API contract, design divergence)
  - **reviewer-quality** — reviews code health (DRY, naming, readability, performance)
  - **reviewer-security** — reviews for security vulnerabilities

### Rule 3. TDD For Non-Trivial Backend Code

- Read `agent_docs/code-quality.md` before writing any code — it has the anti-patterns that cause bugs
- Use TDD (`/tdd`) (refer to `/tests` for writing tests), then implement, then refactor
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

### Rule 6. Bug Reporting

- When given a bug report, just fix it. Don't ask for hand-holding
- Root cause → fix → verify. Check existing tests, add missing coverage
- Use `/fix` to debug and fix specific bugs
- Go to failing CI tests without being told how

### Rule 7. Task Preparation

- Every branch must have a spec folder in `specs/` — use @.claude/references/locate-spec.md to locate or create
- A bare folder with `sessions/` is enough for ad-hoc work; `specs/_templates/` has the full structure
- Write `specs/{issue}/tasks.md` with checklists before starting implementation
- Notify Planning — use `/review-requirements` and `/review-design` before building
- Set up context: read relevant agent docs, check existing patterns
- Update docs (`/update-docs`) after every code change

## Workflow Pipeline

```
/new-issue → /brainstorm → /synthesize → /review-requirements
  → /design → /review-design → /tasks
  → implement with /tdd
  → /qa → /review → /update-docs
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

Full anti-pattern reference (including manual catches): `agent_docs/code-quality.md`

## Documentation

Detailed docs live in `agent_docs/`. **Only read the doc you need** — check `agent_docs/index.md` for the full list.

**Key files:** Schema source of truth is `scripts/create_database.sql`. Test runner is `./tests/run_tests.sh`.

## Current Work

Find `${SPEC_DIR}` via `.claude/references/locate-spec.md`. The spec folder holds all context for the work:

```
specs/{issue}/
├── requirements.md     # What to build — acceptance criteria live here
├── design.md           # How to build it — architecture decisions
├── tasks.md            # Implementation checklist with skill mappings
├── review_findings.md  # Findings from /review (written by reviewer agents)
├── qa_report.md        # Validation results
├── sessions/           # Session history — decisions, progress, blockers
├── qa_debug_sessions/  # QA and debugging session logs
└── brainstorm/         # Planning artifacts and exploration
```

**Which spec files to read depends on your task:**

| Doing this? | Read these first |
|-------------|-----------------|
| Implementing | tasks.md (your task), design.md (approach), requirements.md (criteria) |
| Debugging | Latest sessions/ file, review_findings.md, qa_debug_sessions/ |
| QA/validation | requirements.md (acceptance criteria), review_findings.md |
| Resuming work | Delegate to spec-loader agent, or read latest session file |
| Planning | requirements.md, brainstorm/ (if exists) |

Not all files exist in every spec folder — a bare folder with `sessions/` is enough for ad-hoc work.