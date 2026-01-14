# Melting - Claude Development Guidelines

You are an expert senior engineer working on Melting, a job search automation platform. Follow the architecture and coding guidelines below.

---

## Guides Map

Detailed implementation guides are in `guides/`. Reference these when working on specific tasks:

| Guide | When to Use |
|-------|-------------|
| [dao_guide.md](guides/dao_guide.md) | Writing database operations, creating new DAOs |
| [api_endpoints_guide.md](guides/api_endpoints_guide.md) | Creating FastAPI routes, HTTP handling |
| [agent_tools_guide.md](guides/agent_tools_guide.md) | Building LangChain agent tools |
| [exception_handling_guide.md](guides/exception_handling_guide.md) | Error handling, which exception to use |
| [api_response_conventions.md](guides/api_response_conventions.md) | Response formats, status codes |
| [testing_guide.md](guides/testing_guide.md) | Writing and running tests |

---

## CRITICAL CODING PRINCIPLES - READ FIRST

### VERIFY BEFORE CODING - PREVENT ERRORS
**CRITICAL: Too many coding errors are hurting productivity. ALWAYS verify before making changes:**
- **CHECK method names**: ALWAYS verify the actual method names in a class before calling them (e.g., `search_jobs` not `find_jobs`)
- **CHECK signatures**: Verify if methods are async or sync before calling them
- **CHECK imports**: Ensure classes are imported before using them
- **READ error messages**: Error messages often suggest the fix (e.g., "Did you mean: 'search_jobs'?")
- **VERIFY incrementally**: Test changes step by step rather than making multiple changes at once
- **USE grep/read first**: Before assuming an API, search for its actual definition

Common mistakes to avoid:
- Assuming method names without checking the actual implementation
- Missing await for async methods or using await on sync methods
- Using attributes that don't exist
- Not importing required classes before using them

### NO FALLBACKS OR BACKWARD COMPATIBILITY
- **NEVER add fallbacks, defaults, or backward compatibility unless explicitly requested**
- **Choose ONE implementation approach, not multiple options**
- **Let code fail fast with clear errors instead of silently falling back**
- **Do NOT handle multiple formats or variations unless specifically asked**
- **Do NOT add default values to mask errors**
- **If a required configuration value is missing, throw a ValidationException - do NOT provide a default**
- Example: If expecting a full URL, do NOT also handle owner/repo format as a fallback
- Example: If a config field is missing, do NOT provide a default - let it error
- Example: If a company domain is missing, throw ValidationException - do NOT default to "fake_domain"

### DANGEROUS PATTERNS TO AVOID - THESE MASK ERRORS

#### ❌ NEVER: isinstance/hasattr with else fallbacks
```python
# WRONG - masks type errors
if isinstance(config, dict):
    return config['value']
else:
    return config  # Fallback masks wrong type

# CORRECT - expect the right type
return config['value']  # Will fail clearly if not a dict
```

#### ❌ NEVER: dict.get() with default values
```python
# WRONG - masks missing keys
value = config.get('key', 'default')  # Hides missing config

# CORRECT - fail fast on missing keys
value = config['key']  # Raises KeyError if missing
```

#### ❌ NEVER: Swallowed exceptions
**This is the most dangerous pattern - it hides real problems and makes debugging impossible.**

```python
# WRONG - silently ignores errors (exception swallowing)
try:
    result = risky_operation()
except Exception:
    pass  # Swallows the error - you'll never know what went wrong!

# WRONG - returns default values that mask failures
try:
    data = fetch_critical_data()
    return data
except Exception:
    return {}  # Caller thinks operation succeeded with empty data

# WRONG - logs but continues as if nothing happened
try:
    configure_database()
except Exception as e:
    logger.error(f"Database config failed: {e}")
    # Code continues but database is broken!

# CORRECT - convert to SystemOperationException and fail fast
try:
    result = risky_operation()
except Exception as e:
    raise SystemOperationException(f"Operation failed", e)

# CORRECT - let specific exceptions bubble up if caller should handle them
try:
    data = fetch_user_data(user_id)
except ValidationException:
    # Let this bubble up - caller expects this exception
    raise
except Exception as e:
    # Convert unexpected errors
    raise SystemOperationException(f"Failed to fetch user data", e)
```


**Key principle: If an operation fails, the code should fail fast and clearly - not pretend it succeeded.**

#### ❌ NEVER: Multiple key attempts
```python
# WRONG - trying different keys masks schema problems
value = data.get('id') or data.get('_id') or data.get('ID')

# CORRECT - use the ONE correct key
value = data['id']  # Clear error if schema is wrong
```

## Development Process
The basic process you will follow for all changes is:
Plan → implement → test:
1. Provide a refactoring plan before refactoring
2. When approved, write the code
3. Run tests
4. Repeat for bug passes

---

## Database Migration Guidelines 

### Two Separate Systems for Migrations

1. **`scripts/create_database.sql`** - The "current state" schema
   - Contains the LATEST complete schema
   - Used for: Fresh test database setup, new development environments
   - Run directly, not incrementally

2. **`scripts/migrations/`** - Version-to-version upgrade paths
   - Contains incremental migrations: `v0.1.0_to_v0.2.0_*.sql`
   - Used for: Upgrading existing production databases
   - Preserves data while applying changes

### The Workflow

#### For Test Database Setup (Fresh Install)
```bash
./scripts/setup_test_database.sh
# This runs: create_database.sql (NOT migrations)
# The SQL file contains the LATEST schema directly
```

#### For Production Database Upgrades
```bash
python scripts/run_migrations.py
# This applies migrations: v0.1.0_to_v0.2.0, v0.2.0_to_v0.3.0, etc.
# Incrementally upgrades from current version to latest
```

### Critical Rule: When Adding Schema Changes

When you add a new feature requiring schema changes, you MUST update BOTH files:

1. **Create migration file**: `scripts/migrations/v0.1.0_to_v0.2.0_add_jobs_table.sql`
2. **Update `create_database.sql`**: Apply the same changes to the current schema
3. **Update version at top of `create_database.sql`**
4. **Add version history entry in `create_database.sql`**

### Why Two Systems?

- **Migrations** = For upgrading existing production databases (preserves data)
- **create_database.sql** = For fresh installs and tests (clean slate, latest schema)

### Migration File Rules

- **ONE migration file per version**: Each version transition (e.g., v0.1.0 to v0.2.0) must have exactly ONE migration file
- **Never create multiple files for the same version transition**: This causes migrations to be skipped
- **Use sequential version numbers**: v0.1.0, v0.2.0, v0.3.0, etc. (not v0.2.0a, v0.2.0b)
- **Migration file naming**: `v{from}_to_v{to}_{description}.sql` (e.g., `v0.1.0_to_v0.2.0_add_jobs_table.sql`)

---

## CRITICAL: Debugging and Logging

**ALWAYS CHECK `logs/server.log` FOR ERRORS with the dev server!!**
- This file contains ALL logs: application errors, debug information, AND HTTP requests
- When tests fail or issues occur, ALWAYS check logs/server.log FIRST
- Contains detailed error traces, initialization logs, and HTTP access logs

**ALWAYS CHECK `logs/test_server.log` FOR ERRORS with the test server!!**
- This file contains ALL logs: application errors, debug information, AND HTTP requests
- When tests fail or issues occur, ALWAYS check logs/test_server.log FIRST
- The logs/test_server.log contains detailed error traces, initialization logs, debug information, and HTTP access logs
- When looking at issues found during UI testing, check logs/server.log for frontend-related issues
- When running tests, logs/test_server.log is written to the logs directory

### Logging Conventions

**Always use `app_logger` - never create your own logger with `setup_logger`:**
```python
# CORRECT - use the singleton app_logger
from melting.core.infrastructure.logging import app_logger

app_logger.info("Resume uploaded for user X")

# WRONG - don't create your own logger
from melting.core.infrastructure.logging import setup_logger
logger = setup_logger(__name__)  # Don't do this!
```

**Log at the right layer:**
- **Connectors**: Log I/O operations (uploads, deletes, API calls)
- **Managers**: Log business operations with user context
- **Don't duplicate**: If a manager calls a connector, don't log the same action in both places

**Example - good logging:**
```
Uploaded blob to GCS: users/.../resume.pdf    # Connector: what I/O happened
Resume uploaded for user abc123               # Manager: business context
```

---

## Security: Exception Handling

**NEVER include original exception details in user-facing error messages!**
- **Pass the exception as a parameter to SystemOperationException**: SystemOperationException's constructor will log the stack trace
- **Raise generic messages**: SystemOperationException and ValidationException messages shown to users must be generic
- **Why this matters**: Original exceptions may contain:
  - Database credentials or connection strings
  - Internal file paths and system structure
  - API keys or tokens (Apollo, OpenAI, AWS)
  - SQL queries that reveal schema
  - Third-party service details

### ❌ WRONG: Exposing internal error details
```python
except Exception as e:
    # WRONG - leaks internal details to UI/API
    raise SystemOperationException(f"Apollo API error: {str(e)}")
```

### ✅ CORRECT: Generic user message, detailed logging
```python
except Exception as e:
    # Raise generic message for user
    raise SystemOperationException(f"Failed to search contacts", e)
```

---

## API Response Convention - REQUIRED FOR ALL APIs

1. **Always check the router prefix in `src/melting/api/servers/main.py`**
2. Routers are mounted with specific prefixes. There are two patterns:
   - **Prefix in main.py**: `auth.router` is mounted at `/api/auth`
   - **Prefix in router file**: `jobs.router` and `companies.router` define their own prefixes (`/api/jobs`, `/api/companies`)
3. The full path is: `main.py prefix` + `router prefix` + `route_path`
4. Example: If `auth.py` has `@router.post("/login")` + main.py mounts at `/api/auth` = `/api/auth/login`
   - `jobs.py` has `router = APIRouter(prefix="/api/jobs")` + `@router.get("/{job_id}")` = `/api/jobs/{job_id}`
5. **Never assume** - always verify both the router definition AND the mount point in main.py

## Tool Response Convention - REQUIRED FOR ALL TOOLS

### All Agent tools  MUST return consistent response format:
```python
# SUCCESS response format
{
    "status": "success",  # REQUIRED: Must be exactly "success"
    "message": "Operation completed successfully",  # Optional but recommended
    "data": {...}  # Actual response data
}

# FAILED response format
{
    "status": "failed",   # REQUIRED: Must be exactly "failed"
    "message": "Error description",  # REQUIRED for failures
    "error": "Detailed error info"   # Optional additional error details
}
```

**Status field values:**
- MUST be exactly `"success"` or `"failed"` - no other values allowed
- Never use `"error"` as a status value - use `"failed"` instead

**NEVER use:**
- `"success": true/false` - Use `"status": "success"/"failed"` instead
- `"valid": true/false` as the primary indicator - Can be additional field
- Any other status values like "error", "ok", etc.

This convention ensures consistent error handling across all agent tools and proper UI updates.

## STRICT ARCHITECTURE LAYERS - MUST FOLLOW

### 🔴 CRITICAL: All I/O is Async
**This application uses async/await for ALL I/O operations. NO synchronous database calls, file operations, or network requests.**
- All database operations MUST use async methods (asyncpg, async SQLAlchemy)
- All file operations MUST use aiofiles or async wrappers
- All HTTP requests MUST use httpx (never requests)
- All API routes MUST be async functions
- Manager and DAO methods handling I/O MUST be async

### Layer Definitions and Boundaries

Melting follows a strict layered architecture: **Route → Manager → DAO**. **NEVER violate these boundaries:**

```
┌─────────────────────────────────────────────────────┐
│                    FRONTEND LAYER                    │
│  React UI (frontend/) - TypeScript only             │
│  ↓ Communicates via HTTP/SSE only ↓                 │
├─────────────────────────────────────────────────────┤
│                     API LAYER                        │
│  FastAPI Routes (api/routes/)                       │
│  - Request/response handling                        │
│  - Authentication/authorization                     │
│  - Input validation                                 │
│  - NO business logic - only delegation              │
│  ↓ Calls core managers ↓                            │
├─────────────────────────────────────────────────────┤
│                     CORE LAYER                       │
│  Business Logic Managers (core/)                    │
│  - CompanyManager (company CRUD, enrichment, search,│
│    contact discovery, contact enrichment)           │
│  - TrackingManager (company/job/contact tracking)   │
│  - JobLifecycleManager (job application workflow)   │
│  - OutreachManager (messaging, email campaigns)     │
│  - TemplateManager (email template CRUD)            │
│  - SourcingManager (company discovery/sourcing)     │
│  - Services (auth, users, admin)                    │
│  - Domain models and exceptions                     │
│  - NO direct HTTP handling                          │
│  - NO direct database queries                       │
│  ↓ Uses DAOs for data access ↓                      │
├─────────────────────────────────────────────────────┤
│                      DAO LAYER                       │
│  Data Access Objects (core/dao/)                    │
│  - Database queries and connections                 │
│  - File system operations (S3)                      │
│  - Transaction management                           │
│  - NO business logic - only CRUD                    │
│  ↓ Accesses storage systems ↓                       │
├─────────────────────────────────────────────────────┤
│                   STORAGE LAYER                      │
│  PostgreSQL, AWS S3, External APIs                  │
└─────────────────────────────────────────────────────┘
```

### STRICT RULES BY LAYER

#### API Layer (api/routes/)
- **MUST**: Only handle HTTP concerns (request/response)
- **MUST**: Delegate all logic to Core layer
- **MUST**: Use `@handle_exceptions()` decorator
- **NEVER**: Contain business logic
- **NEVER**: Access database directly
- **NEVER**: Make decisions - only route

#### Core Layer (core/)
- **MUST**: Contain all business logic
- **MUST**: Use managers pattern (CompanyManager, TrackingManager, JobLifecycleManager, etc.)
- **MUST**: Validate business rules
- **MUST**: Use DAOs for all data access
- **NEVER**: Import from api/routes
- **NEVER**: Handle HTTP directly
- **NEVER**: Execute raw SQL

#### DAO Layer (core/dao/)
- **MUST**: Handle all database operations
- **MUST**: Inherit from `BaseDAO` for connection management
- **MUST**: Manage connections and transactions
- **MUST**: Return domain objects or dicts
- **NEVER**: Contain business logic
- **NEVER**: Make business decisions
- **NEVER**: Import from api/ or higher layers

**BaseDAO Pattern**: All DAOs inherit from `BaseDAO` which provides:
- `_execute_query(query_func, error_message)` - Single query with auto connection management
- `_execute_in_transaction(transaction_func, error_message)` - Atomic transactions

Example DAO:
```python
from melting.core.dao.base_dao import BaseDAO

class JobsDAO(BaseDAO):
    async def get_by_id(self, job_id: str):
        async def query(conn):
            row = await conn.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id)
            return Job(**dict(row)) if row else None
        return await self._execute_query(query, "Failed to fetch job")
```

See `src/melting/core/dao/base_dao.py` for full documentation.

### Common Architecture Violations to AVOID

#### ⚠️ CRITICAL RULE: Routes and Agent Tools NEVER Access DAO Directly
**API Routes and Agent Tools MUST NEVER call the DAO layer directly. They MUST go through the Core layer managers (CompanyManager, TrackingManager, JobLifecycleManager, OutreachManager, etc.).**

This is non-negotiable. Direct DAO access from routes or tools:
- Bypasses business logic and validation
- Violates separation of concerns
- Makes testing difficult
- Creates maintenance nightmares
- Leads to inconsistent behavior

#### ❌ WRONG: Business logic in routes
```python
# api/routes/jobs.py
@router.post("/jobs/search")
async def search_jobs(data: dict):
    # WRONG: Business logic in route
    if data["salary_min"] < 0:
        raise ValueError("Invalid salary")
    # Should delegate to manager
```

#### ✅ CORRECT: Route delegates to core layer
```python
# api/routes/jobs.py
@router.post("/jobs/search")
async def search_jobs(data: dict):
    # CORRECT: Delegate to manager
    return await job_lifecycle_manager.search_jobs(**data)

# core/job_lifecycle_manager.py
async def search_jobs(self, salary_min: int, ...):
    # Business logic here
    if salary_min < 0:
        raise ValidationException("Invalid salary")
```

#### ❌ WRONG: Direct database access in core managers
```python
# core/job_lifecycle_manager.py
async def get_job(self, id: str):
    # WRONG: Direct SQL in manager
    conn = await asyncpg.connect(...)
    result = await conn.fetch("SELECT * FROM jobs WHERE id = $1", id)
```

#### ✅ CORRECT: Core managers use DAO
```python
# core/job_lifecycle_manager.py
async def get_job(self, id: str):
    # CORRECT: Use DAO
    return await self.jobs_dao.get_by_id(id)
```

#### ❌ WRONG: Routes or Agent Tools directly accessing DAO
```python
# api/routes/jobs.py or agents/company_expert_tools.py
@router.get("/jobs/{id}")
async def get_job(id: str):
    # WRONG: Routes/Tools should NEVER access DAO directly
    return await jobs_dao.get_by_id(id)
```

#### ✅ CORRECT: Routes/Tools use Core layer
```python
# api/routes/jobs.py or agents/company_expert_tools.py
@router.get("/jobs/{id}")
async def get_job(id: str):
    # CORRECT: Routes/Tools MUST go through Core layer managers
    return await job_hunt_manager.get_job(id)
```

---

## Melting Architecture Overview

### File System Layout

```
src/melting/
├── core/
│   ├── company/               # Company domain manager
│   │   ├── company_manager.py     # Company CRUD, enrichment, search, contacts, job discovery, research, news
│   │   └── research_service.py    # Company research reports using Claude web search
│   │
│   ├── scraper_webhook_handler.py  # Handles scraper service webhook callbacks
│   │
│   ├── company_lifecycle_manager.py  # Company tracking + pursuit workflow
│   ├── job_lifecycle_manager.py      # Job application workflow (activities, interviews)
│   │
│   ├── hunt_manager.py        # Hunt feature orchestration (job + contact matching)
│   │
│   ├── onboarding_manager.py  # New user creation workflow (applications, approval, invites)
│   │
│   ├── sourcing/              # Company discovery/sourcing domain
│   │   └── sourcing_manager.py    # Source scraping (startups.gallery)
│   │
│   ├── outreach/              # Communication workflows
│   │   ├── sequence_manager.py    # Sequence CRUD, enrollment, contact tracking
│   │   ├── sequence_executor.py   # Sequence step execution, scheduling
│   │   ├── message_manager.py     # Message sending, drafting, templates
│   │   ├── template_manager.py    # Template CRUD, preferences, rendering
│   │   ├── inbox_monitoring.py    # Gmail inbox scanning for responses
│   │   └── template_renderer.py   # Template rendering (templates + variables)
│   │
│   ├── users/                 # Existing user management
│   │   ├── user_manager.py       # User context, resume, Gmail, dashboard stats
│   │   ├── document_service.py   # Resume/document storage (GCS)
│   │   └── profile_models.py     # UserProfile, Skill, Goal, etc. (used by profile agent)
│   │
│   ├── admin/                 # Internal admin tooling (Melting developers only)
│   │   └── admin_manager.py   # User management & platform usage stats
│   │
│   ├── auth/                  # Authentication, authorization & password management
│   │   ├── auth_manager.py       # Login, registration, password reset, session management
│   │   ├── auth_middleware.py    # JWT validation middleware
│   │   ├── auth_config.py        # JWT secret configuration
│   │   ├── auth_utils.py         # Password hashing, validation, reset tokens
│   │   ├── user_context.py       # Current user context (thread-local)
│   │   ├── request_context.py    # Request context model
│   │   ├── request_context_cache.py  # User session caching
│   │   └── session_utils.py      # Session utilities
│   │
│   ├── security/              # Security utilities
│   │   └── llm_sanitizer.py   # Prompt injection protection
│   │
│   ├── llm/                   # LLM abstraction layer
│   │   ├── llm_manager.py         # Unified interface with quota, rate limiting, tracking
│   │   ├── langchain_wrapper.py   # MeltingChatModel for LangGraph compatibility
│   │   └── providers/             # Provider implementations (OpenAI, Anthropic)
│   │
│   ├── usage_tracking/        # API usage tracking & quotas
│   │   ├── base_usage_tracker.py      # Base class with shared CRUD
│   │   ├── apollo_usage_tracker.py    # Apollo (monthly quotas, admin unlimited)
│   │   ├── gmail_usage_tracker.py     # Gmail (no quotas, visibility only)
│   │   └── llm_usage_tracker.py       # LLM (daily quotas, admin unlimited)
│   │
│   ├── dao/                   # Centralized data access layer (17 DAOs)
│   │   ├── base_dao.py
│   │   ├── jobs_dao.py            # Jobs + user tracking
│   │   ├── companies_dao.py       # Companies + user tracking
│   │   ├── contacts_dao.py        # Contacts + user tracking
│   │   ├── contact_relationships_dao.py  # User-contact relationship metadata (notes, tags)
│   │   ├── users_dao.py
│   │   ├── applications_dao.py    # User onboarding applications
│   │   ├── messages_dao.py
│   │   ├── templates_dao.py       # Templates + user preferences
│   │   ├── notifications_dao.py   # User notifications
│   │   ├── intelligence_dao.py    # Daily intelligence reports
│   │   ├── pipeline_dao.py        # Pipeline/dashboard stats
│   │   ├── scraping_dao.py        # Scraping queue + state
│   │   ├── api_usage_dao.py       # Unified usage tracking (all services)
│   │   ├── hunt_results_dao.py    # Hunt job + contact matches
│   │   ├── sequences_dao.py       # Outreach sequences + enrollments
│   │   ├── job_activities_dao.py  # Job application activities/timeline
│   │   ├── agent_conversations_dao.py
│   │   └── models.py
│   │
│   ├── infrastructure/        # Cross-cutting technical concerns
│   │   ├── database.py        # DB connection management
│   │   ├── pool_manager.py    # Connection pooling
│   │   ├── logging.py         # Logging setup
│   │   ├── rate_limiter.py    # Inbound API rate limiting (FastAPI middleware)
│   │   ├── client_rate_limiter.py  # Outbound client rate limiting (Apollo, Gmail, ATS)
│   │   ├── sse.py             # SSE channel management for real-time updates
│   │   └── thread_pool.py     # Thread executor
│   │
│   ├── utils/                 # Pure utilities (no external services)
│   │   ├── datetime_utils.py  # Date parsing
│   │   ├── encryption.py      # Token encryption
│   │   ├── jsonb_utils.py     # Dict transformation for DB rows
│   │   └── resume_parser.py   # File text extraction
│   │
│   ├── exceptions.py          # Custom exception classes
│   ├── config.py              # Configuration
│   └── response_handler.py    # API response formatting
│
├── agents/                    # LangChain AI agents
│   ├── agent_base.py          # Base agent class
│   ├── agent_prompt.py        # Prompt templates
│   ├── company_expert_agent.py   # Company research agent
│   ├── company_expert_tools.py   # Tools for company agent
│   ├── hunt_agent.py             # Unified job + contact matching agent
│   ├── hunt_agent_tools.py       # Tools for hunt agent
│   ├── messaging_agent.py        # Email composition agent
│   ├── messaging_agent_tools.py  # Tools for messaging agent (incl. contact relationship)
│   ├── profile_agent.py          # User profile management agent
│   ├── profile_agent_tools.py    # Tools for profile agent
│   ├── conversation_manager.py   # Agent conversation state
│   └── prompts/                  # System prompts (markdown files)
│       ├── company_expert_system_prompt.md
│       ├── hunt_agent_system_prompt.md
│       ├── messaging_agent_system_prompt.md
│       └── profile_agent_system_prompt.md
│
├── connectors/                # External API clients
│   ├── apollo_client.py       # Apollo.io API
│   ├── gmail_client.py        # Gmail API
│   ├── gcs_client.py          # Google Cloud Storage
│   └── scraper_client.py      # Scraper microservice client (queues jobs, receives webhooks)
│
├── api/
│   ├── routes/                # FastAPI endpoints (14 files, consolidated)
│   │   ├── admin.py           # Admin user management, usage stats
│   │   ├── applications.py    # User onboarding & application review
│   │   ├── auth.py            # Authentication (login, register, password reset)
│   │   ├── companies.py       # Companies + jobs + contacts (multi-router)
│   │   ├── company_expert.py  # AI agent endpoints
│   │   ├── frontend.py        # Frontend static file serving
│   │   ├── gmail.py           # Gmail OAuth & operations
│   │   ├── hunt.py            # Hunt feature (job discovery, contact matching)
│   │   ├── outreach.py        # Messages + templates + outreach reports (multi-router)
│   │   ├── pipeline.py        # Pipeline stats (/api/pipeline/stats)
│   │   ├── profile_agent.py   # Profile agent endpoints
│   │   ├── reports.py         # Discovery reports (/api/reports/discovery)
│   │   ├── users.py           # User settings, resume, usage
│   │   └── webhooks.py        # Microservice webhooks (scraper callbacks)
│   │
│   └── servers/
│       └── main.py            # FastAPI application
│
├── tasks/                     # Scheduled background tasks
│   ├── scheduler.py           # APScheduler setup and job definitions
│   ├── career_scraping.py     # Career page scraping task (calls scraper microservice)
│   └── company_sourcing.py    # Company sourcing task (calls scraper microservice)
│
└── __init__.py

services/                      # Standalone microservices (run on GCE VMs)
└── scraper/                   # Browser automation + job board API service
    ├── main.py                # FastAPI application setup
    ├── models.py              # Pydantic request/response models
    ├── api/routes/            # FastAPI endpoints
    │   ├── health.py          # Health check endpoints
    │   ├── queue.py           # Job queue endpoints (/queue/career)
    │   └── scraping.py        # Direct scraping endpoints
    ├── connectors/            # ATS API clients (extract jobs + metadata)
    │   ├── greenhouse_client.py  # Greenhouse API + redirect detection
    │   ├── lever_client.py       # Lever API + redirect detection
    │   ├── ashby_client.py       # Ashby API + metadata (salary, remote, benefits)
    │   ├── dover_client.py       # Dover API + metadata (salary, equity, visa)
    │   └── yc_client.py          # YC job board + metadata (salary, experience, skills)
    ├── core/
    │   └── ...                    # Queue, worker, config, health, logging
    │   ├── job_queue.py          # SQLite job queue with WAL mode
    │   ├── background_worker.py  # Async worker for queued jobs
    │   ├── health.py             # System health monitoring
    │   ├── rate_limiter.py       # Rate limiting for ATS APIs
    │   └── jobs/
    │       ├── job_fetcher.py    # Smart routing: API vs Playwright
    │       └── job_board_router.py  # Detects job board type from URL
    └── scrapers/
        ├── career_page/          # Playwright + LLM extraction
        ├── startups_gallery/     # startups.gallery scraper
        └── site_crawl/           # Company blog/news discovery (RSS, sitemap, date extraction)
```

**Key Architecture Notes:**
- **Route → Manager → DAO**: Simple 3-layer architecture:
  - Routes delegate to managers (no business logic in routes)
  - Managers contain all business logic and use DAOs for data access
  - DAOs handle all database operations
- **Domain Managers** (core layer):
  - `company/` = CompanyManager - company CRUD, enrichment, search, contact discovery, contact enrichment, news discovery
  - `company_lifecycle_manager.py` = CompanyLifecycleManager - company tracking + pursuit workflow
  - `job_lifecycle_manager.py` = JobLifecycleManager - job application workflow (activities, timelines, interviews)
  - `hunt_manager.py` = HuntManager - hunt feature orchestration, job + contact match persistence
  - `sourcing/` = SourcingManager - company discovery from external sources
  - `outreach/` = SequenceManager + MessageManager + TemplateManager - sequences, messaging, templates
- **Centralized DAO**: All DAOs are in `core/dao/` (not domain-specific)
- **Agents**: LangChain agents in `agents/` with tools and conversation management:
  - Company Expert - company research and analysis
  - Hunt Agent - unified job + contact matching (finds matching jobs and recommends contacts based on user profile)
  - Messaging Agent - email composition with personalization (uses contact relationship data for context)
  - Profile Agent - user profile management and generation
- **LLM Abstraction**: All LLM calls go through `core/llm/`:
  - `LLMManager` provides quota checking, rate limiting, usage tracking
  - `MeltingChatModel` wraps LLMManager for LangGraph streaming compatibility
  - `providers/` contains provider implementations (OpenAI, Anthropic)
  - See `src/melting/core/llm/README.md` for full documentation
- **External Clients**: API clients in `connectors/` (Apollo, Gmail, GCS, scraper)
- **Scraper Microservice**: Job and news discovery runs on a separate GCE VM (`e2-standard-4`):
  - Main app calls `connectors/scraper_client.py` → queues job → webhook callback with results
  - **Smart routing**: Microservice detects job board type and routes appropriately:
    - Greenhouse/Lever/Ashby/Dover/YC URLs → uses ATS APIs (fast, no browser needed)
    - ATS redirects to custom page → falls back to Playwright
    - Custom career pages → Playwright + LLM extraction
    - ATS clients extract rich metadata (salary, remote policy, equity, visa, benefits) for job enrichment
  - **News discovery**: Site crawl finds company blogs via RSS feeds, sitemaps, and common paths
  - **Real-time updates**: SSE endpoints for jobs, research, and news (`/api/companies/{id}/*/events`)
  - Job queue uses SQLite with WAL mode, persisted to `/app/data/jobs.db`
  - See `services/README.md` for deployment and monitoring
- **Tasks**: Scheduled background jobs in `tasks/` (uses APScheduler, runs within FastAPI lifespan)
  - `career_scraping.py` and `company_sourcing.py` call `scraper_client` to delegate to microservice
- **Infrastructure vs Utils**:
  - `infrastructure/` = Technical plumbing (DB, logging, pooling, rate limiting)
  - `utils/` = Pure functions (no I/O, stateless)
- **Rate Limiting**: Two systems exist:
  - `rate_limiter.py` = Inbound (protects our API via middleware)
  - `client_rate_limiter.py` = Outbound (protects us from third-party API limits)
  - Main app connectors (Apollo, Gmail) use `InMemoryRateLimiter` or `PerUserRateLimiter`
  - Scraper microservice has its own rate limiter for ATS APIs (Greenhouse, Lever, Ashby, Dover, YC)

## Testing Strategy

**Important**: Tests use a separate database (`melting_test`) from development (`melting_db`). Run `./scripts/setup_test_database.sh` to create the test database.

### Test Structure

```
tests/
├── module/          # Unit tests (no server required)
│   ├── test_*_manager.py      # Manager tests (company, outreach, template, sourcing)
│   ├── test_*_lifecycle_manager.py  # Lifecycle manager tests (company, job, contact)
│   ├── test_template_renderer.py
│   ├── test_*_dao.py          # DAO tests
│   └── ...
├── e2e/             # Integration tests (requires running server)
│   ├── test_auth_flow.py
│   ├── test_apollo_integration.py
│   ├── test_company_search_workflow.py
│   └── ...
├── conftest.py      # Shared fixtures
└── run_tests.sh     # Test runner script
```

### Running Tests

```bash
./tests/run_tests.sh                    # All tests
./tests/run_tests.sh --module           # Unit tests only (fast)
./tests/run_tests.sh --e2e              # Integration tests (starts server)
./tests/run_tests.sh --test test_job_manager:test_search  # Specific test
./tests/run_tests.sh --coverage         # With coverage report
./tests/run_tests.sh --info-logs --test-output  # Debug mode
```

**Debugging failures**: Check `logs/test_server.log` for E2E test errors.

---

### Circular Dependency Prevention

Use TYPE_CHECKING for type hints:

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from melting.core.company import CompanyManager

class TrackingManager:
    def __init__(self, company_manager: Optional["CompanyManager"] = None):
        if company_manager is None:
            # Late import
            from melting.core.company import company_manager
            company_manager = company_manager
        self.company_manager = company_manager
```

---

@AGENTS.md
