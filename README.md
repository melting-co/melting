# Melting.io

AI-powered job search automation platform. Scrapes jobs from company career pages, discovers hiring managers via Apollo.io, and helps generate personalized outreach.

## Quick Start

```bash
# 1. Setup
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Edit with your API keys

# 2. Database
./scripts/setup_test_database.sh

# 3. Run
./run_dev_server.sh  # http://localhost:8000

# 4. Test
./tests/run_tests.sh
```

## Project Structure

```
src/melting/
├── core/                  # Business logic layer
│   ├── auth/              # Authentication & sessions
│   ├── jobs/              # Job search & management (job_manager, job_tracking_manager)
│   ├── companies/         # Company enrichment & tracking (company_manager, company_pipeline_manager)
│   ├── contacts/          # Contact discovery (contact_manager, contact_tracking_manager)
│   ├── messages/          # Email operations (message_manager, gmail_service)
│   ├── templates/         # Email template management (template_manager, template_renderer)
│   ├── users/             # User management & onboarding (user_manager, onboarding_manager)
│   ├── usage_tracking/    # API usage tracking (Apollo, Gmail, LLM)
│   ├── dao/               # Data access objects (all DB operations)
│   ├── infrastructure/    # Technical plumbing (database, pool_manager, logging, thread_pool)
│   ├── utils/             # Pure utilities (datetime, encryption, jsonb, resume_parser)
│   ├── helpers/           # External API helpers (domain_finder, job_board_discovery)
│   └── security/          # Security utilities (LLM sanitizer)
├── api/
│   ├── routes/            # FastAPI endpoints
│   ├── servers/           # FastAPI application
│   └── rate_limiter.py    # Rate limiting middleware
├── connectors/            # External API clients (Apollo, OpenAI, Gmail, ATS platforms)
├── agents/                # LangChain agents & tools
├── scrapers/              # External source scrapers (startups.gallery, etc.)
└── tasks/                 # Scheduled background tasks (daily intelligence pipeline)
```

### Key API Modules

| Module | Endpoints | Purpose |
|--------|-----------|---------|
| `auth` | `/api/auth/*` | Login, logout, session management |
| `applications` | `/api/applications/*` | User onboarding, application submission, admin review |
| `companies` | `/api/companies/*` | Company search, tracking, enrichment |
| `jobs` | `/api/jobs/*` | Job tracking and management |
| `contacts` | `/api/contacts/*` | Contact discovery and enrichment |
| `messages` | `/api/messages/*` | Email drafting, sending, batch operations |
| `templates` | `/api/templates/*` | Email template CRUD, preview, validation |
| `agents` | `/api/agents/*` | AI company expert agent, conversations |
| `gmail` | `/api/gmail/*` | Gmail OAuth and operations |
| `users` | `/api/users/*` | User profile, settings, usage stats |
| `admin` | `/api/admin/*` | Platform admin, user management |
| `reports` | `/api/reports/*` | Daily intelligence reports |

## Documentation

| Location | Purpose |
|----------|---------|
| `CLAUDE.md` | Architecture principles, coding standards, layer boundaries |
| `guides/` | Implementation guides (DAO, API endpoints, agents, exceptions, testing) |
| `src/melting/core/*/README.md` | Domain-specific documentation (jobs, contacts, messages, templates, users, security) |
| `docs/` | Feature docs (Apollo integration, scraping, CI pipeline, roadmap) |

## Testing

Uses **separate test database** (`melting_test`) - never touches dev data.

```bash
./tests/run_tests.sh               # All tests
./tests/run_tests.sh --module      # Unit tests (fast, no server)
./tests/run_tests.sh --e2e         # Integration tests (starts server)
./tests/run_tests.sh --test test_job_manager:test_search  # Specific test
./tests/run_tests.sh --coverage    # With coverage report
```

**Debugging**: Check `logs/test_server.log` for test failures.

## Third-Party APIs

| Service | Purpose | Config |
|---------|---------|--------|
| **Apollo.io** | Company enrichment, contact discovery | `APOLLO_API_KEY` |
| **OpenAI** | GPT-4 for agents, text generation | `OPENAI_API_KEY` |
| **Anthropic** | Claude for AI tasks | `ANTHROPIC_API_KEY` |
| **Gmail** | Email sending/tracking | OAuth credentials |
| **GCS** | Resume storage | Google Cloud credentials |

Job board integrations: **Greenhouse**, **Lever**, **Ashby** (no API keys needed).

## Daily Intelligence Pipeline

Automated company discovery system that runs daily:

1. **Scrape** (6:00 AM) - Scrapes external sources (startups.gallery news/jobs) for companies with recent funding or hiring activity
2. **Queue** - Deduplicates by domain, matches with Apollo, queues for enrichment
3. **Enrich** (6:30 AM) - Creates/updates companies in DB, enriches via Apollo, discovers jobs from career pages
4. **Report** - Generates daily reports viewable in the Reports page

**Manual trigger**: Admins can run the pipeline on-demand via `/api/admin/scheduler/run-daily-intelligence`

**Adding new sources**: Implement `BaseScraper` in `scrapers/`, add to `scrape_and_queue.py`

## Architecture Principles

- **Async everywhere** - All I/O uses async/await (asyncpg, httpx, aiofiles)
- **Strict layering** - API routes → Managers → DAOs → Storage (never skip layers)
- **Fail fast** - No fallbacks, no silent errors, no default values for missing config
- **Domain-driven** - Code organized by feature domain, not technical layer

## Key Commands

```bash
./run_dev_server.sh                   # Start dev server (port 8000)
./scripts/run_test_server.sh          # Start test server (port 8001)
./scripts/setup_test_database.sh      # Create/reset test DB
python scripts/run_migrations.py      # Apply DB migrations
./scripts/backup_database.sh          # Backup production DB
tail -f logs/server.log               # View server logs
```

## Environment Variables

See `.env.example` for all options. Required:

```bash
DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD  # PostgreSQL
OPENAI_API_KEY          # For AI agents
JWT_SECRET_KEY          # Auth tokens (generate: python -c "import secrets; print(secrets.token_urlsafe(32))")
MELTING_MASTER_KEY      # Encryption (generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
```

Optional usage limits:
```bash
APOLLO_MONTHLY_CREDITS=1000       # Apollo API credits per month (global)
APOLLO_PER_USER_CREDITS=200       # Apollo credits per user per month
LLM_DAILY_TOKENS=50000000         # LLM tokens per day (global) - 50M default
LLM_PER_USER_DAILY_TOKENS=500000  # LLM tokens per user per day - 500K default
```
