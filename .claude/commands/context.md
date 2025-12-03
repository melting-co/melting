# Load Context

Load key project files based on the task you're working on.

## What are you working on?

**Options:** `api` | `database` | `testing` | `agents` | `frontend` | `security` | `general`

---

## Context by Task Type

### API Work
Working on API routes, request/response handling, or HTTP endpoints.

**Read these files:**
- `CLAUDE.md` - Architecture rules, especially API layer section
- `src/melting/api/servers/main.py` - Router mounting and prefixes
- `src/melting/api/routes/` - Existing route patterns
- Relevant manager in `src/melting/core/` for the domain you're working on

**Key reminders:**
- Routes delegate to managers (no business logic in routes)
- Check router prefix in main.py + route decorator for full path
- Response format: `{"status": "success/failed", "data": ...}`
- Use `@handle_exceptions()` decorator

---

### Database Work
Working on schema changes, migrations, DAOs, or queries.

**Read these files:**
- `CLAUDE.md` - Database migration guidelines, DAO layer rules
- `scripts/create_database.sql` - Current schema (source of truth)
- `scripts/migrations/` - Recent migrations for patterns
- `src/melting/core/dao/base_dao.py` - BaseDAO pattern
- Relevant DAO in `src/melting/core/dao/`

**Key reminders:**
- DAOs inherit from BaseDAO
- Use `_execute_query()` or `_execute_in_transaction()`
- Parameterized queries only (`$1, $2`)
- Update BOTH migration file AND create_database.sql

---

### Testing
Writing or debugging tests.

**Read these files:**
- `guides/testing_guide.md` - Full testing guide
- `tests/conftest.py` - Fixtures and test setup
- `tests/module/` - Module test examples
- `tests/e2e/` - E2E test examples

**Key reminders:**
- Module tests mock DAOs
- E2E tests use `test_runner` fixture
- Check `logs/test_server.log` for errors
- Run specific tests: `./tests/run_tests.sh --test test_name`

---

### Agents
Working on AI agents, tools, or LangChain/LangGraph.

**Read these files:**
- `AGENTS.md` - Agent architecture rules
- `.tessl/RULES.md` - Tessl tile rules
- `src/melting/agents/` - Agent implementations
- `src/melting/agents/tools/` - Agent tools

**Key reminders:**
- Tools return `{"status": "success/failed", ...}`
- Tools go through managers (not DAOs directly)
- Use `mcp__tessl__query_library_docs` for library questions

---

### Frontend
Working on React UI or frontend-backend integration.

**Read these files:**
- `frontend/src/` - React components and pages
- `src/melting/api/routes/` - Backend endpoints the frontend calls
- `src/melting/api/servers/main.py` - API route prefixes

**Key reminders:**
- Check `logs/server.log` for backend errors during UI testing
- API responses follow `{"status": "success/failed", "data": ...}`
- Full endpoint path = main.py prefix + router prefix + route path

---

### Security
Security review, vulnerability fixes, or security tooling.

**Read these files:**
- `docs/LINTING_AND_SECURITY.md` - Full security tool documentation
- `.semgrep.yml` - Custom Semgrep rules
- `pyproject.toml` - Ruff/Bandit configuration
- `scripts/linting/` - Custom linter source
- `CLAUDE.md` - Exception handling rules (Security section)

**Key reminders:**
- Never expose internal exception details to users
- Parameterized queries for all SQL
- Run `/security-scan` for automated checks

---

### General
Starting a new session or need broad context.

**Read these files:**
- `CLAUDE.md` - Core coding principles and architecture
- `AGENTS.md` - Agent rules
- `plans/ROADMAP.md` - Current priorities and roadmap

**Key reminders:**
- Activate venv: `source venv/bin/activate`
- Run from project root
- Check logs when debugging: `logs/server.log` or `logs/test_server.log`

---

## Quick Reference

| Task | Primary Files |
|------|---------------|
| API | `CLAUDE.md`, `main.py`, `routes/` |
| Database | `CLAUDE.md`, `create_database.sql`, `dao/` |
| Testing | `testing_guide.md`, `conftest.py` |
| Agents | `AGENTS.md`, `.tessl/RULES.md`, `agents/` |
| Frontend | `frontend/src/`, `routes/` |
| Security | `LINTING_AND_SECURITY.md`, `.semgrep.yml` |
| General | `CLAUDE.md`, `AGENTS.md`, `ROADMAP.md` |
