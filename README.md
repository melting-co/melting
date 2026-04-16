# Melting

AI-powered job search automation platform. Chat with Claude agents to search and apply for jobs. Track companies, jobs, and contacts. Discover jobs from career pages, find hiring managers via Apollo.io, and send personalized outreach sequences.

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
│   │   ├── auth_manager.py    # Login, registration, password reset
│   │   ├── auth_middleware.py # JWT validation, route protection
│   │   ├── session_utils.py   # Session token management
│   │   └── user_context.py    # Current user injection
│   │
│   ├── dao/                   # Data access objects
│   │   ├── base_dao.py        # BaseDAO with connection management
│   │   ├── companies_dao.py   # Global companies
│   │   ├── company_tracking_dao.py
│   │   ├── job_tracking_dao.py
│   │   ├── contact_tracking_dao.py
│   │   ├── interview_dao.py
│   │   ├── signals_dao.py     # Company signals (funding, hiring, news)
│   │   ├── pending_signals_dao.py
│   │   ├── tasks_dao.py       # User tasks
│   │   ├── outreach_messages_dao.py
│   │   ├── outreach_templates_dao.py
│   │   ├── users_dao.py
│   │   ├── admin_dao.py
│   │   ├── api_usage_dao.py
│   │   ├── agent_runs_dao.py
│   │   ├── chat_sessions_dao.py
│   │   ├── chat_messages_dao.py
│   │   ├── platform_credits_dao.py
│   │   └── mcp_oauth_dao.py
│   │
│   ├── models/                # Pydantic models
│   │   ├── entities.py        # DB entity models (Company, Job, Contact, etc.)
│   │   ├── schemas.py         # JSONB structures, manager response schemas
│   │   ├── api_requests.py    # REST API request bodies
│   │   ├── enums.py           # Enums and validation sets
│   │   └── common.py          # Shared models (AsyncOperationStatus, etc.)
│   │
│   ├── outreach/              # Outreach subsystem
│   │   ├── outreach_manager.py    # Email drafts, sending, inbox
│   │   ├── sequence_manager.py    # Multi-step campaigns
│   │   ├── template_manager.py    # Email templates CRUD
│   │   └── template_renderer.py   # Variable substitution
│   │
│   ├── llm/                   # LLM abstraction
│   │   ├── llm_manager.py     # Unified interface
│   │   └── providers/         # OpenAI, Anthropic
│   │
│   ├── agent/                 # Agent chat subsystem
│   │   ├── agent_manager.py   # Session CRUD, run lifecycle, credit checks
│   │   ├── agent_stream.py    # Streaming turn execution, SSE event dispatch
│   │   ├── agent_config.py    # Agent definitions, skill sync
│   │   ├── claude_managed_agent_client.py  # Anthropic Managed Agent SDK wrapper
│   │   ├── tool_handlers.py   # MCP tool routing for agent
│   │   └── models.py          # AgentRun, AgentRunStatus, state machine
│   │
│   ├── usage_tracking/        # API quota tracking
│   │   ├── apollo_usage_tracker.py
│   │   ├── gmail_usage_tracker.py
│   │   └── llm_usage_tracker.py
│   │
│   ├── utils/                 # Pure utilities
│   │   ├── datetime_utils.py
│   │   ├── encryption.py
│   │   ├── jsonb_utils.py
│   │   └── resume_parser.py
│   │
│   ├── company_manager.py           # Company CRUD, enrichment, research
│   ├── company_tracking_manager.py  # User's tracked companies
│   ├── job_tracking_manager.py      # User's tracked jobs + applications
│   ├── contact_tracking_manager.py  # User's tracked contacts
│   ├── interview_manager.py         # Interview scheduling, outcomes
│   ├── signals_manager.py           # Company signals processing
│   ├── task_manager.py              # User task management
│   ├── application_manager.py       # Job application snapshots
│   ├── linkedin_manager.py          # LinkedIn connect requests via extension
│   ├── capture_manager.py           # Job capture from extension popup
│   ├── resume_generator_manager.py  # Tailored resume generation
│   ├── cover_letter_manager.py      # Cover letter generation
│   ├── user_manager.py              # User settings, resume, preferences
│   ├── admin_manager.py             # Admin user management, stats
│   ├── mcp_oauth_manager.py         # MCP OAuth flow
│   └── exceptions.py                # Custom exception classes
│
├── api/
│   ├── routes/                # FastAPI endpoints
│   │   ├── auth.py            # Login, logout, password reset
│   │   ├── admin.py           # User management, platform stats, credits
│   │   ├── agents.py          # Agent runs, cancel, SSE stream
│   │   ├── chat.py            # Chat sessions, messages
│   │   ├── users.py           # User profile, resume, preferences
│   │   ├── companies.py       # Company search, enrichment, tracking, jobs, contacts
│   │   ├── outreach.py        # Templates, drafts, conversations
│   │   ├── sequences.py       # Outreach sequences, enrollments
│   │   ├── signals.py         # Company signals (funding, hiring, news)
│   │   ├── tasks.py           # User task management
│   │   ├── gmail.py           # Gmail OAuth, sync
│   │   ├── mcp_oauth.py       # MCP server OAuth flow
│   │   ├── prompts.py         # Prompt retrieval for frontend
│   │   ├── skills.py          # Skills autocomplete
│   │   ├── internal.py        # Scraper webhooks
│   │   └── frontend.py        # SPA static file serving
│   └── servers/
│       └── main.py            # FastAPI application
│
├── connectors/                # External API clients
│   ├── apollo_client.py       # Apollo.io (company/contact enrichment)
│   ├── gmail_client.py        # Gmail API (send/receive emails)
│   ├── gcs_client.py          # Google Cloud Storage
│   └── scraper_client.py      # Scraper microservice client
│
├── infra/                     # Infrastructure utilities
│   ├── database.py            # DB connection management
│   ├── pool_manager.py        # Connection pooling
│   ├── logging.py             # app_logger setup
│   ├── rate_limiter.py        # Inbound API rate limiting
│   ├── client_rate_limiter.py # Outbound API rate limiting
│   ├── sse.py                 # Server-Sent Events
│   ├── agent_sse.py           # Multiplexed SSE for agent events
│   ├── sentry.py              # Sentry error tracking
│   └── extension_websocket.py # Chrome extension WebSocket
│
├── tasks/                     # Background tasks
│   ├── scheduler.py           # APScheduler setup
│   ├── sequence_processing.py # Sequence step execution
│   └── mcp_oauth_cleanup.py   # Token cleanup
│
└── mcp_server/                # MCP server for Claude Desktop
    ├── app.py                 # FastMCP application
    ├── auth.py                # MCP authentication
    ├── helpers.py             # Response formatting (enrichment extraction, salary, names)
    ├── tools/                 # MCP tools by domain (return entities/dicts directly)
    │   ├── company_tools.py
    │   ├── job_tools.py
    │   ├── contact_tools.py
    │   ├── linkedin_tools.py
    │   ├── outreach_tools.py
    │   ├── application_tools.py
    │   └── user_tools.py
    ├── resources/             # MCP resources
    └── prompts/               # MCP prompts

extension/                     # Chrome Extension (Manifest V3)
├── manifest.json
├── esbuild.config.mjs         # Bundler config
├── src/
│   ├── background/            # Service worker modules
│   │   ├── connection.js      # WebSocket lifecycle
│   │   ├── capture.js         # Job capture + ATS detection
│   │   ├── linkedin-ops.js    # LinkedIn connect orchestration
│   │   ├── form-ops.js        # Form extract/fill/submit
│   │   └── messages.js        # Message router
│   └── content/               # Content script modules
│       ├── capture/job.js     # Job extraction pipeline (JSON-LD, site-specific, OG)
│       ├── linkedin/connect.js # LinkedIn DOM automation
│       ├── form/              # Form extraction + filling
│       └── panel.js           # In-page UI (Shadow DOM)
├── dist/                      # Built output (gitignored)
├── content-main.js            # MAIN world script (test API)
└── popup/                     # Extension popup UI

services/scraper-v2/           # Scraper microservice (GCE VM)
├── src/app.py                 # FastAPI application
├── src/api/                   # Health, queue endpoints
├── src/ats/                   # ATS clients (Greenhouse, Lever, Ashby, Dover, YC, Workday)
├── src/discovery/             # Smart routing logic
├── src/browser/               # Patchright stealth browser
├── src/llm/                   # LLM-based extraction
└── src/queue/                 # Worker pool + webhooks
```

### Key API Endpoints

| Prefix | Purpose |
|--------|---------|
| `/api/auth/*` | Login, logout, password reset, session management |
| `/api/admin/*` | User management, platform stats, credits |
| `/api/agents/*` | Agent runs, cancel, SSE stream |
| `/api/chat/sessions/*` | Chat sessions, messages |
| `/api/users/*` | User profile, resume, preferences |
| `/api/companies/*` | Company search, enrichment, tracking, jobs, contacts |
| `/api/outreach/*` | Templates, drafts, conversations |
| `/api/sequences/*` | Outreach sequences, enrollments |
| `/api/signals/*` | Company signals (funding, hiring, news) |
| `/api/tasks/*` | User task management |
| `/api/gmail/*` | Gmail OAuth, sync |
| `/api/mcp-oauth/*` | MCP server OAuth flow |
| `/api/internal/*` | Scraper webhooks |
| `/ws/extension` | Chrome extension WebSocket |
| `/mcp` | MCP server endpoint for Claude Desktop |

## Documentation

### Getting Started
| Document | Purpose |
|----------|---------|
| `CLAUDE.md` | **Start here** - Architecture principles, coding standards |
| `docs/developer_setup.md` | Full development environment setup guide |
| `docs/conductor.md` | Using Conductor for cloud development |

### Quick Reference (`agent_docs/`)
| Document | Purpose |
|----------|---------|
| `index.md` | Documentation index |
| `architecture.md` | System architecture overview |
| `agent-chat.md` | Agent chat system (SSE, run lifecycle, credits) |
| `backend-patterns.md` | API and manager patterns |
| `database.md` | Database schema and conventions |
| `testing.md` | Testing patterns |

### Detailed Documentation (`docs/`)
| Document | Purpose |
|----------|---------|
| `extension.md` | Chrome extension and auto-apply system |
| `deployment.md` | Server setup, CI/CD pipeline |
| `ci_pipeline.md` | GitHub Actions configuration |
| `linting_and_security.md` | Linting tools, security scanners |
| `signal_sources.md` | Signal scraping pipeline |
| `ui_testing.md` | Automated UI testing with Playwright MCP |
| `coding_agent_practices.md` | Claude Code setup and workflows |
| `gcp/` | GCP deployment and architecture |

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
| **Anthropic** | Agent chat (Managed Agents SDK) + LLM | `ANTHROPIC_API_KEY` |
| **Gmail** | Email sending/tracking | OAuth credentials |
| **GCS** | Resume storage, content | Google Cloud credentials |
| **Sentry** | Error tracking | `SENTRY_DSN` |
| **Scraper Service** | Job/news discovery | `SCRAPER_SERVICE_URL`, `SCRAPER_AUTH_TOKEN` |

Job board integrations: **Greenhouse**, **Lever**, **Ashby**, **Dover**, **YC**, **Workday**, **Welcome to the Jungle** (handled by scraper microservice).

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
- **Centralized DAOs** - 15 DAOs in `core/dao/` handle all database operations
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
ANTHROPIC_API_KEY       # For agent chat (Managed Agents)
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
APOLLO_MONTHLY_CREDITS=5040       # Apollo credits per month (Basic plan)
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
