# Melting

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
│   ├── company/           # CompanyManager - company CRUD, enrichment, search, contact discovery, research, news
│   ├── company_lifecycle_manager.py # CompanyLifecycleManager - company tracking + pursuit workflow
│   ├── job_lifecycle_manager.py     # JobLifecycleManager - job application workflow (activities, interviews)
│   ├── hunt_manager.py    # HuntManager - hunt feature orchestration, job + contact matching
│   ├── sourcing/          # SourcingManager - company discovery from external sources
│   ├── outreach/          # OutreachManager + TemplateManager - messaging, email campaigns, inbox monitoring
│   ├── users/             # UserManager - user context, resume, Gmail, profile models
│   ├── admin/             # AdminManager - user management & platform usage stats
│   ├── llm/               # LLM abstraction (LLMManager, providers, LangChain wrapper)
│   ├── usage_tracking/    # API usage tracking (Apollo, Gmail, LLM)
│   ├── dao/               # Data access objects (14 DAOs for all DB operations)
│   ├── infrastructure/    # Technical plumbing (database, pool_manager, logging, rate_limiter)
│   ├── utils/             # Pure utilities (datetime, encryption, jsonb, resume_parser)
│   └── security/          # Security utilities (LLM sanitizer)
├── api/
│   ├── routes/            # FastAPI endpoints
│   └── servers/           # FastAPI application
├── connectors/            # External API clients (Apollo, Gmail, GCS, scraper microservice)
├── agents/                # LangChain agents (company expert, hunt, profile)
└── tasks/                 # Scheduled background tasks (scheduler.py)

services/                  # Standalone microservices (run on GCE VMs)
└── scraper/               # Job & news discovery service (smart routing: API or Playwright)
    ├── main.py            # FastAPI application
    ├── api/routes/        # Health, queue, and scraping endpoints
    ├── connectors/        # ATS API clients (Greenhouse, Lever, Ashby, Dover, YC)
    ├── core/              # Job queue, browser pool, smart routing
    └── scrapers/          # Career page, startups.gallery, site_crawl (blog/news discovery)
```

### Key API Modules

| Module | Endpoints | Purpose |
|--------|-----------|---------|
| `auth` | `/api/auth/*` | Login, logout, password reset, session management |
| `applications` | `/api/applications/*` | User onboarding, application submission, admin review |
| `companies` | `/api/companies/*` | Company search, tracking, enrichment, discovery pipeline, research, news |
| `jobs` | `/api/jobs/*` | Job tracking and management |
| `contacts` | `/api/contacts/*` | Contact discovery and enrichment |
| `pipeline` | `/api/pipeline/*` | Dashboard stats (companies, jobs, contacts, messages by status) |
| `reports` | `/api/reports/*` | Discovery reports (daily intelligence) |
| `messages` | `/api/messages/*` | Email drafting, sending, batch operations |
| `templates` | `/api/templates/*` | Email template CRUD, preview, validation |
| `outreach` | `/api/outreach/*` | Outreach reports (responses, follow-ups, dead leads) |
| `agents` | `/api/agents/*` | AI company expert agent, conversations |
| `hunt` | `/api/hunt/*` | Hunt feature (job discovery, contact matching) |
| `profile` | `/api/profile/*` | Profile agent for user profile management |
| `gmail` | `/api/gmail/*` | Gmail OAuth and operations |
| `users` | `/api/users/*` | User settings, resume, usage stats |
| `admin` | `/api/admin/*` | Platform admin, user management, usage stats, news discovery failures |
| `webhooks` | `/api/webhooks/*` | Microservice webhooks (scraper callbacks) |

## Documentation

| Location | Purpose |
|----------|---------|
| `CLAUDE.md` | Architecture principles, coding standards, layer boundaries |
| `guides/` | Implementation guides (DAO, API endpoints, agents, exceptions, testing) |
| `src/melting/core/llm/README.md` | LLM abstraction layer documentation |
| `src/melting/core/users/README.md` | Users domain documentation |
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

## Third-Party APIs & Services

| Service | Purpose | Config |
|---------|---------|--------|
| **Apollo.io** | Company enrichment, contact discovery | `APOLLO_API_KEY` |
| **OpenAI** | GPT-4 for agents, text generation | `OPENAI_API_KEY` |
| **Anthropic** | Claude for company research (web search) | `ANTHROPIC_API_KEY` |
| **Gmail** | Email sending/tracking | OAuth credentials |
| **GCS** | Resume storage | Google Cloud credentials |
| **Scraper Service** | Browser automation (Playwright) | `SCRAPER_SERVICE_URL`, `SCRAPER_AUTH_TOKEN` |

Job board integrations: **Greenhouse**, **Lever**, **Ashby**, **Dover**, **YC** (handled by scraper microservice, no API keys needed).

## Rate Limiting

The platform implements two types of rate limiting:

### Inbound Rate Limiting (API Protection)
- **File**: `core/infrastructure/rate_limiter.py`
- **Purpose**: Protects our API from abuse
- **Implementation**: FastAPI middleware with path-based rules
- **Scope**: Per-endpoint limits (e.g., 3 login attempts/min, 60 job searches/min)

### Outbound Rate Limiting (Third-Party API Protection)
- **File**: `core/infrastructure/client_rate_limiter.py`
- **Purpose**: Prevents hitting third-party API rate limits
- **Implementation**: Thread-safe `asyncio.Lock` based limiters

| Client | Rate Limit | Pattern |
|--------|-----------|---------|
| Apollo | 50 req/min | Sliding window |
| Gmail | 20/min per-user + 500/min platform | Hybrid |
| ATS APIs* | 1 sec between requests | Min delay |

*ATS rate limiting (Greenhouse, Lever, Ashby, Dover, YC) is handled by the scraper microservice.

## Daily Intelligence Pipeline

Automated company discovery and outreach monitoring with three scheduled tasks:

### Morning: Company Sourcing (Run Locally)

**Note:** Due to bot detection on startups.gallery, this must be run locally using your residential IP. See `services/README.md` for details.

```bash
cd services/scraper
python local_gallery_scraper.py 7  # Scrape last 7 days, post to production
```

**Flow:**
1. **Scrape** - Runs locally, scrapes startups.gallery for companies with recent funding or hiring activity
2. **Post** - Sends results to production webhook (`/api/webhooks/scraper/gallery-results`)
3. **Process** - Main app enriches via Apollo, discovers job board URLs, scrapes career pages
4. **Report** - Generates daily reports viewable in the Intelligence page

**Automating:** Set up a local cron job (see `services/README.md` for crontab example).

**Implementation**: `services/scraper/local_gallery_scraper.py` → webhook → `core/sourcing/sourcing_manager.py`

### Morning: Inbox Monitoring (7:00 AM)
Scans Gmail inboxes for contact responses and produces daily outreach reports:
1. **Scan** - Gets contacts in `waiting_for_response` or `needs_reply` status
2. **Match** - Searches Gmail inbox (last 24h) for responses in tracked threads
3. **Categorize** - Identifies respondents, contacts needing follow-up, and dead leads
4. **Notify** - Creates daily outreach report notification for each user with activity

**Implementation**: `core/outreach/inbox_monitoring.py` → scheduled via `tasks/scheduler.py`

### Career Page Scraping (On-Demand + Nightly at 2:00 AM)
Job discovery uses smart routing to choose the fastest method:

**On-Demand** (user-triggered):
1. **Trigger** - User clicks "Find Jobs" in UI or agent calls `find_jobs` tool
2. **Queue** - Main app calls scraper service, job queued with `job_scrape_status='queued'`
3. **Smart Route** - Microservice detects job board type:
   - Greenhouse/Lever/Ashby/Dover/YC URLs → uses ATS APIs (fast, no browser)
   - ATS redirects to custom page → falls back to Playwright
   - Custom career pages → Playwright + LLM extraction
4. **Callback** - Scraper sends webhook to main app with results (HMAC-signed)
5. **Notify** - SSE pushes real-time update to frontend, toast shows "Found X jobs"

**Nightly Batch** (2:00 AM):
- Same flow but triggered by scheduler for companies needing refresh

**Implementation**:
- On-demand: `companies.py` route → `company_manager.py` → `scraper_client.py` → scraper microservice → webhook → `webhooks.py`
- Nightly: `tasks/career_scraping.py` → same flow
- Job queue: SQLite with WAL mode at `/app/data/jobs.db` on scraper VM

### Manual Triggers
- **Admin panel**: Search company → click "Scrape Career Page" to trigger immediately
- **API**: `POST /api/companies/discovery/run` - Run discovery pipeline

**Adding new sources**: Create a scraper class in `scrapers/`, integrate with `sourcing_manager.py`

## Architecture Principles

- **Async everywhere** - All I/O uses async/await (asyncpg, httpx, aiofiles)
- **Strict layering** - API routes → Core managers → DAOs → Storage (never skip layers)
- **Manager pattern** - Domain managers (CompanyManager, TrackingManager, JobLifecycleManager, HuntManager, etc.) contain all business logic
- **Centralized DAOs** - 14 DAOs in `core/dao/` handle all database operations
- **Fail fast** - No fallbacks, no silent errors, no default values for missing config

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

Scraper microservice:
```bash
SCRAPER_SERVICE_URL=http://10.128.0.2:8080  # GCE VM internal IP
SCRAPER_AUTH_TOKEN=your-token               # Auth token for scraper service
SCRAPER_WEBHOOK_SECRET=your-secret          # HMAC secret for webhook verification
MAIN_APP_URL=https://melting.live           # URL for scraper to send webhooks
```

Optional usage limits:
```bash
APOLLO_MONTHLY_CREDITS=1000       # Apollo API credits per month (global)
APOLLO_PER_USER_CREDITS=200       # Apollo credits per user per month
LLM_DAILY_TOKENS=50000000         # LLM tokens per day (global) - 50M default
LLM_PER_USER_DAILY_TOKENS=500000  # LLM tokens per user per day - 500K default
```

System email (for password reset):
```bash
SYSTEM_GMAIL_EMAIL=your-system@gmail.com              # Gmail account for transactional emails
SYSTEM_GMAIL_REFRESH_TOKEN_ENCRYPTED=<encrypted>      # Encrypted OAuth refresh token
TOKEN_ENCRYPTION_KEY=<fernet-key>                     # For encrypting/decrypting tokens
```

## Password Requirements

User passwords must meet these requirements:
- Minimum 12 characters
- At least one uppercase letter
- At least one lowercase letter
- At least one digit
- At least one special character (!@#$%^&*)
