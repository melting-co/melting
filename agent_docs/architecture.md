# Architecture

## Layer Diagram

```
┌─────────────────────────────────────────────────────┐
│                     API LAYER                        │
│  FastAPI Routes (api/routes/)                       │
│  - Request/response handling                        │
│  - Authentication via get_current_user_id           │
│  - Input validation                                 │
│  - NO business logic - only delegation              │
│  ↓ Calls core managers ↓                            │
├─────────────────────────────────────────────────────┤
│                     CORE LAYER                       │
│  Business Logic Managers (core/)                    │
│  - CompanyManager (company CRUD, enrichment)        │
│  - CompanyTrackingManager (tracked companies)       │
│  - JobTrackingManager (tracked jobs, workflow)      │
│  - ContactRelationshipManager (contact relationships)│
│  - OutreachManager (outreach lifecycle)             │
│  - TemplateManager (email templates)                │
│  - UserManager (user settings, resume)              │
│  - ResumeGeneratorManager (tailored resumes)        │
│  - CoverLetterManager (cover letters)               │
│  - AutoApplyManager (extension orchestration)       │
│  - Domain models and exceptions                     │
│  ↓ Uses DAOs for data access ↓                      │
├─────────────────────────────────────────────────────┤
│                      DAO LAYER                       │
│  Data Access Objects (core/dao/)                    │
│  - All inherit from BaseDAO                         │
│  - Database queries and connections                 │
│  - Transaction management                           │
│  - NO business logic - only CRUD                    │
│  ↓ Accesses storage systems ↓                       │
├─────────────────────────────────────────────────────┤
│                   STORAGE LAYER                      │
│  PostgreSQL, GCS, External APIs (Apollo, Gmail)     │
└─────────────────────────────────────────────────────┘
```

## File Structure

```
src/melting/
├── core/                          # Business logic layer
│   ├── auth/                      # Authentication & sessions
│   │   ├── auth_manager.py        # Login, registration
│   │   ├── auth_middleware.py     # JWT validation
│   │   └── user_context.py        # Current user context
│   │
│   ├── dao/                       # Data access layer
│   │   ├── base_dao.py            # BaseDAO with connection management
│   │   ├── companies_dao.py       # Global companies
│   │   ├── company_tracking_dao.py
│   │   ├── job_tracking_dao.py
│   │   ├── contact_tracking_dao.py
│   │   └── ...
│   │
│   ├── llm/                       # LLM abstraction
│   │   └── llm_manager.py         # Unified LLM interface
│   │
│   ├── company_manager.py         # Company CRUD, enrichment
│   ├── company_tracking_manager.py
│   ├── job_tracking_manager.py
│   ├── contact_relationship_manager.py
│   ├── outreach_manager.py
│   ├── template_manager.py
│   ├── user_manager.py
│   ├── resume_generator_manager.py # Tailored resume generation (per-job)
│   ├── cover_letter_manager.py    # Cover letter generation (per-job)
│   ├── auto_apply_manager.py      # Chrome extension auto-apply orchestration
│   ├── exceptions.py              # Custom exceptions
│   └── config.py
│
├── api/
│   ├── routes/                    # FastAPI endpoints
│   │   ├── auth.py
│   │   ├── companies.py
│   │   ├── tracking/
│   │   │   ├── companies.py
│   │   │   ├── jobs.py
│   │   │   └── contacts.py
│   │   ├── sequences.py
│   │   ├── outreach.py
│   │   └── users.py
│   └── servers/
│       └── main.py                # FastAPI app + router mounts
│
├── connectors/                    # External API clients
│   ├── apollo_client.py           # Apollo.io enrichment
│   ├── gmail_client.py            # Gmail API
│   ├── gcs_client.py              # Google Cloud Storage
│   └── scraper_client.py          # Scraper microservice
│
├── infra/                         # Infrastructure
│   ├── database.py                # DB connection
│   ├── pool_manager.py            # Connection pooling
│   ├── logging.py                 # app_logger
│   └── rate_limiter.py
│
├── mcp_server/                    # MCP server for Claude
│   ├── app.py                     # FastMCP application
│   └── tools/                     # MCP tools by domain
│
└── tasks/                         # Background jobs
    └── scheduler.py               # APScheduler setup

extension/                         # Chrome Extension
├── manifest.json
├── background.js                  # Service worker
├── content.js                     # Form extraction/filling
└── popup/

services/scraper-v2/               # Scraper microservice
├── src/app.py                     # FastAPI entry point
├── src/queue/worker.py            # Async job queue + webhook delivery
├── src/ats/                       # ATS HTTP clients (ashby, greenhouse, lever, dover, yc)
├── src/browser/                   # Patchright + browserforge stealth browser
├── src/discovery/                 # 2-path routing + job discovery
└── src/llm/                       # OpenAI-based job extraction
```

## Domain Concepts

| Entity | Description | Key Fields |
|--------|-------------|------------|
| Company | Target company | domain, name, enrichment data |
| Job | Job listing at company | title, url, location, salary |
| Contact | Person at company | name, email, title, linkedin |
| Sequence | Outreach campaign | steps, templates, timing |
| Template | Email template | subject, body, variables |

## Tracking vs Global

- **Global entities** (companies, jobs, contacts): Shared across users
- **Tracking entities** (user_tracked_*): Per-user tracking with status, notes

## Key Patterns

- **Singletons**: DAOs and managers are module-level singletons
- **Async everywhere**: All I/O is async
- **BaseDAO**: All DAOs inherit from BaseDAO for connection management
- **Fail fast**: No fallbacks, no silent defaults
