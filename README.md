# Melting

AI-powered job search automation platform. Track companies, jobs, and contacts. Discover jobs from career pages, find hiring managers via Apollo.io, and send personalized outreach sequences.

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
├── core/                      # Business logic layer
│   ├── auth/                  # Authentication & sessions
│   ├── llm/                   # LLM abstraction (LLMManager, providers)
│   ├── usage_tracking/        # API usage tracking (Apollo, Gmail, LLM)
│   ├── dao/                   # Data access objects (11 DAOs)
│   ├── utils/                 # Pure utilities (datetime, encryption, jsonb)
│   │
│   ├── company_manager.py           # Company CRUD, enrichment, search, research
│   ├── company_tracking_manager.py  # User's tracked companies
│   ├── job_tracking_manager.py      # User's tracked jobs + application workflow
│   ├── contact_relationship_manager.py  # User's tracked contacts + outreach
│   ├── sequence_manager.py          # Outreach sequences
│   ├── template_manager.py          # Email templates CRUD
│   ├── template_renderer.py         # Template variable rendering
│   ├── email_operations.py          # Email sending via Gmail
│   ├── user_manager.py              # User settings, resume, preferences
│   ├── admin_manager.py             # Admin user management, platform stats
│   └── exceptions.py                # Custom exception classes
│
├── api/
│   ├── routes/                # FastAPI endpoints
│   │   ├── auth.py            # Login, logout, password reset
│   │   ├── admin.py           # Applications, user management, stats
│   │   ├── users.py           # User settings, resume, usage
│   │   ├── companies.py       # Company search, enrichment, jobs, contacts, news
│   │   ├── tracking/          # User pipeline (tracked entities)
│   │   │   ├── companies.py   # Tracked companies
│   │   │   ├── jobs.py        # Tracked jobs + application workflow
│   │   │   └── contacts.py    # Tracked contacts + outreach
│   │   ├── sequences.py       # Outreach sequences
│   │   ├── outreach.py        # Templates, drafts, conversations
│   │   ├── gmail.py           # Gmail OAuth
│   │   ├── internal.py        # Scraper microservice webhooks
│   │   └── frontend.py        # SPA static file serving
│   └── servers/
│       └── main.py            # FastAPI application
│
├── connectors/                # External API clients
│   ├── apollo_client.py       # Apollo.io (company/contact enrichment)
│   ├── gmail_client.py        # Gmail API (send/receive emails)
│   ├── gcs_client.py          # Google Cloud Storage (resume storage)
│   └── scraper_client.py      # Scraper microservice client
│
├── infra/                     # Infrastructure utilities
│   ├── database.py            # DB connection management
│   ├── pool_manager.py        # Connection pooling
│   ├── logging.py             # Logging setup
│   ├── rate_limiter.py        # Inbound API rate limiting
│   ├── client_rate_limiter.py # Outbound API rate limiting
│   ├── sse.py                 # Server-Sent Events
│   └── thread_pool.py         # Thread executor
│
├── tasks/                     # Scheduled background tasks
│   ├── scheduler.py           # APScheduler setup
│   └── sequence_processing.py # Sequence step execution
│
├── mcp_server/                # MCP server for Claude Desktop
│   ├── tools/                 # MCP tools (jobs, companies, contacts, auto-apply)
│   └── models/                # Response models
│
└── infra/
    └── extension_websocket.py # WebSocket for Chrome extension

extension/                     # Chrome Extension (Manifest V3)
├── background.js              # Service worker
├── content.js                 # Form extraction/filling
└── popup/                     # Extension UI

services/                      # Standalone microservices (GCE VMs)
└── scraper/                   # Job & news discovery service
    ├── main.py                # FastAPI application
    ├── api/routes/            # Health, queue, scraping endpoints
    ├── connectors/            # ATS API clients (Greenhouse, Lever, Ashby, Dover, YC)
    ├── core/                  # Job queue, worker, smart routing
    └── scrapers/              # Career page, startups.gallery, site crawl
```

### Key API Endpoints

| Prefix | Purpose |
|--------|---------|
| `/api/auth/*` | Login, logout, password reset, session management |
| `/api/admin/*` | Applications, user management, platform stats |
| `/api/users/*` | User settings, resume, usage stats |
| `/api/companies/*` | Company search, enrichment, job/contact discovery |
| `/api/tracking/companies/*` | User's tracked companies |
| `/api/tracking/jobs/*` | User's tracked jobs, application workflow |
| `/api/tracking/contacts/*` | User's tracked contacts, outreach |
| `/api/sequences/*` | Outreach sequence management |
| `/api/outreach/*` | Templates, drafts, conversations |
| `/api/gmail/*` | Gmail OAuth and connection status |
| `/api/internal/*` | Scraper microservice webhooks |
| `/api/extension/ws` | Chrome extension WebSocket |
| `/mcp` | MCP server endpoint for Claude Desktop |

## Documentation

### Getting Started
| Document | Purpose |
|----------|---------|
| `CLAUDE.md` | **Start here** - Architecture principles, coding standards, layer boundaries |
| `README.md` | Project overview and quick reference |

### Implementation Guides (`guides/`)
| Guide | Purpose |
|-------|---------|
| `dao_guide.md` | Writing database operations, creating new DAOs |
| `api_endpoints_guide.md` | Creating FastAPI routes, HTTP handling |
| `api_response_conventions.md` | Response formats, status codes |
| `exception_handling_guide.md` | Error handling, which exception to use |
| `testing_guide.md` | Writing and running tests |

### Infrastructure & Deployment (`docs/`)
| Document | Purpose |
|----------|---------|
| `AUTO_APPLY.md` | Auto-apply system (extension, MCP, WebSocket architecture) |
| `mcp_local_testing.md` | Testing MCP server with Claude Desktop |
| `server_ci_cd.md` | Dev/prod server setup, CI/CD pipeline |
| `CI_PIPELINE.md` | GitHub Actions CI configuration |
| `LINTING_AND_SECURITY.md` | Linting tools, security scanners, custom checkers |
| `gcp_deployment/ARCHITECTURE.md` | GCP architecture (Cloud Run + GCE scraper) |
| `gcp_deployment/gcp-deployment-setup.md` | GCP resource setup, secrets, deployment |
| `gcp_deployment/MANAGING_SERVICES.md` | Managing deployed services |

### Code-Level Documentation
| Location | Purpose |
|----------|---------|
| `src/melting/core/dao/README.md` | DAO patterns and BaseDAO usage |
| `src/melting/core/llm/README.md` | LLM abstraction layer (providers, quotas) |

## Testing

Uses **separate test database** (`melting_test`) - never touches dev data.

```bash
./tests/run_tests.sh                                        # All tests
./tests/run_tests.sh --integration                          # Integration tests
./tests/run_tests.sh --test test_companies_dao              # Specific test file
./tests/run_tests.sh --test test_companies_dao:test_create  # Specific test function
./tests/run_tests.sh --coverage                             # With coverage report
```

**Debugging**: Check `logs/test_server.log` for test failures.

## Third-Party APIs & Services

| Service | Purpose | Config |
|---------|---------|--------|
| **Apollo.io** | Company enrichment, contact discovery | `APOLLO_API_KEY` |
| **OpenAI** | LLM for text generation | `OPENAI_API_KEY` |
| **Anthropic** | Claude for research (web search) | `ANTHROPIC_API_KEY` |
| **Gmail** | Email sending/tracking | OAuth credentials |
| **GCS** | Resume storage | Google Cloud credentials |
| **Scraper Service** | Job/news discovery | `SCRAPER_SERVICE_URL`, `SCRAPER_AUTH_TOKEN` |

Job board integrations: **Greenhouse**, **Lever**, **Ashby**, **Dover**, **YC** (handled by scraper microservice).

## Rate Limiting

### Inbound (API Protection)
- **File**: `infra/rate_limiter.py`
- **Purpose**: Protects API from abuse
- **Implementation**: FastAPI middleware with path-based rules

### Outbound (Third-Party APIs)
- **File**: `infra/client_rate_limiter.py`
- **Purpose**: Prevents hitting third-party rate limits

| Client | Rate Limit |
|--------|-----------|
| Apollo | 50 req/min |
| Gmail | 20/min per-user + 500/min platform |
| ATS APIs* | 1 sec between requests |

*ATS rate limiting handled by scraper microservice.

## Career Page Scraping

Job discovery uses smart routing to choose the fastest method:

**On-Demand** (user-triggered):
1. **Trigger** - User clicks "Find Jobs" in UI
2. **Queue** - Main app calls scraper service
3. **Smart Route** - Microservice detects job board type:
   - Greenhouse/Lever/Ashby/Dover/YC URLs → uses ATS APIs (fast)
   - Custom career pages → Playwright + LLM extraction
4. **Callback** - Scraper sends webhook with results (HMAC-signed)
5. **Notify** - SSE pushes real-time update to frontend

**Implementation**: `companies.py` route → `company_manager.py` → `scraper_client.py` → scraper microservice → webhook → `internal.py`

## Architecture Principles

- **Async everywhere** - All I/O uses async/await (asyncpg, httpx, aiofiles)
- **Strict layering** - API routes → Core managers → DAOs → Storage (never skip layers)
- **Manager pattern** - Domain managers contain all business logic
- **Centralized DAOs** - 11 DAOs in `core/dao/` handle all database operations
- **Fail fast** - No fallbacks, no silent errors, no default values for missing config

## Auto-Apply System

Claude can automate job applications via MCP tools and a Chrome extension:

```
Claude Desktop → MCP Tools → AutoApplyManager → WebSocket → Chrome Extension
```

**Components:**
- **MCP Server** (`/mcp`): Exposes tools like `get_form_structure`, `fill_form_fields`, `submit_application`
- **AutoApplyManager** (`core/auto_apply_manager.py`): Orchestrates extension commands
- **WebSocket** (`/api/extension/ws`): Real-time communication with Chrome extension
- **Chrome Extension** (`extension/`): Extracts forms, fills fields, submits applications

**Workflow:**
1. Claude calls `get_form_structure(job_id)` → Opens Chrome tab, extracts form fields
2. Claude calls `fill_form_fields(job_id, tab_id, fields)` → Fills form with user data
3. Claude calls `submit_application(job_id, tab_id)` → Submits and tracks status

See `docs/AUTO_APPLY.md` for full architecture documentation.

## Key Commands

```bash
./run_dev_server.sh                   # Start dev server (port 8000)
./tests/run_tests.sh                  # Run tests (starts test server automatically)
./scripts/setup_test_database.sh      # Create/reset test DB
python scripts/run_migrations.py      # Apply DB migrations
./scripts/backup_database.sh          # Backup production DB
tail -f logs/server.log               # View server logs
```

## Environment Variables

See `.env.example` for all options. Required:

```bash
DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD  # PostgreSQL
OPENAI_API_KEY          # For LLM operations
JWT_SECRET_KEY          # Auth tokens
MELTING_MASTER_KEY      # Encryption key
```

Scraper microservice:
```bash
SCRAPER_SERVICE_URL=http://10.128.0.2:8080  # GCE VM internal IP
SCRAPER_AUTH_TOKEN=your-token               # Auth token
SCRAPER_WEBHOOK_SECRET=your-secret          # HMAC secret
MAIN_APP_URL=https://melting.live           # Webhook callback URL
```

Optional usage limits:
```bash
APOLLO_MONTHLY_CREDITS=1000       # Apollo credits per month
APOLLO_PER_USER_CREDITS=200       # Apollo credits per user per month
LLM_DAILY_TOKENS=50000000         # LLM tokens per day
LLM_PER_USER_DAILY_TOKENS=500000  # LLM tokens per user per day
```

## Password Requirements

User passwords must meet:
- Minimum 12 characters
- At least one uppercase letter
- At least one lowercase letter
- At least one digit
- At least one special character (!@#$%^&*)
