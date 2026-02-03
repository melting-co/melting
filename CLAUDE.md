# Melting - Claude Development Guidelines

You are an expert senior engineer working on Melting, a job search automation platform. Follow the architecture and coding guidelines below.

---

## Guides Map

Detailed implementation guides are in `guides/`. Reference these when working on specific tasks:

| Guide | When to Use |
|-------|-------------|
| [dao_guide.md](guides/dao_guide.md) | Writing database operations, creating new DAOs |
| [api_endpoints_guide.md](guides/api_endpoints_guide.md) | Creating FastAPI routes, HTTP handling |
| [exception_handling_guide.md](guides/exception_handling_guide.md) | Error handling, which exception to use |
| [api_response_conventions.md](guides/api_response_conventions.md) | Response formats, status codes |
| [testing_guide.md](guides/testing_guide.md) | Writing and running tests |
| [AUTO_APPLY.md](docs/AUTO_APPLY.md) | Auto-apply system (extension, MCP, WebSocket) |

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
from melting.infra.logging import app_logger

app_logger.info("Resume uploaded for user X")

# WRONG - don't create your own logger
from melting.infra.logging import setup_logger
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

### ✅ CORRECT: Generic user message, automatic logging
```python
except Exception as e:
    # Generic message for user; passing `e` auto-logs the full stack trace
    raise SystemOperationException("Failed to search contacts", e)
```

When you pass the original exception as the second parameter to `SystemOperationException`, it automatically logs the full stack trace to `logs/server.log` while only showing the generic message to the user.

---

## API Response Convention - REQUIRED FOR ALL APIs

1. **Always check the router prefix in `src/melting/api/servers/main.py`**
2. Routers are mounted with specific prefixes in main.py:
   - `auth.router` is mounted at `/api/auth`
   - `companies.router` is mounted at `/api/companies`
   - `tracking_companies.router` is mounted at `/api/tracking/companies`
   - etc.
3. The full path is: `main.py prefix` + `route_path`
4. Example: If `auth.py` has `@router.post("/login")` and main.py mounts at `/api/auth` → `/api/auth/login`
5. **Never assume** - always verify both the router definition AND the mount point in main.py

---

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
│  - CompanyManager (company CRUD, enrichment)        │
│  - CompanyTrackingManager (tracked companies)       │
│  - JobTrackingManager (tracked jobs, workflow)      │
│  - ContactRelationshipManager (contacts, outreach)  │
│  - SequenceManager (outreach sequences)             │
│  - TemplateManager (email templates)                │
│  - UserManager (user settings, resume)              │
│  - AdminManager (admin operations)                  │
│  - Domain models and exceptions                     │
│  - NO direct HTTP handling                          │
│  - NO direct database queries                       │
│  ↓ Uses DAOs for data access ↓                      │
├─────────────────────────────────────────────────────┤
│                      DAO LAYER                       │
│  Data Access Objects (core/dao/)                    │
│  - Database queries and connections                 │
│  - File system operations (GCS)                     │
│  - Transaction management                           │
│  - NO business logic - only CRUD                    │
│  ↓ Accesses storage systems ↓                       │
├─────────────────────────────────────────────────────┤
│                   STORAGE LAYER                      │
│  PostgreSQL, GCS, External APIs                     │
└─────────────────────────────────────────────────────┘
```

### STRICT RULES BY LAYER

#### API Layer (api/routes/)
- **MUST**: Only handle HTTP concerns (request/response)
- **MUST**: Delegate all logic to Core layer
- **NEVER**: Contain business logic
- **NEVER**: Access database directly
- **NEVER**: Make decisions - only route

#### Core Layer (core/)
- **MUST**: Contain all business logic
- **MUST**: Use managers pattern (CompanyManager, JobTrackingManager, etc.)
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
- `_execute_query(query_func, error_message)` - Single query with auto connection acquire/release
- `_execute_in_transaction(transaction_func, error_message)` - Atomic transactions

**Connection Pool**: The actual pool is managed by `infra/pool_manager.py` (`ThreadAwarePoolManager`), which handles pool-per-thread/event-loop. BaseDAO uses `infra/database.py` convenience functions to acquire/release connections.

Example DAO:
```python
from melting.core.dao.base_dao import BaseDAO

class JobTrackingDAO(BaseDAO):
    async def get_by_id(self, job_id: str, user_id: str):
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM user_jobs WHERE job_id = $1 AND user_id = $2",
                job_id, user_id
            )
            return dict(row) if row else None
        return await self._execute_query(query, "Failed to fetch job")
```

See `src/melting/core/dao/base_dao.py` for full documentation.

### Common Architecture Violations to AVOID

#### ⚠️ CRITICAL RULE: Routes NEVER Access DAO Directly
**API Routes MUST NEVER call the DAO layer directly. They MUST go through the Core layer managers.**

This is non-negotiable. Direct DAO access from routes:
- Bypasses business logic and validation
- Violates separation of concerns
- Makes testing difficult
- Creates maintenance nightmares
- Leads to inconsistent behavior

#### ❌ WRONG: Business logic in routes
```python
# api/routes/tracking/jobs.py
@router.post("")
async def track_job(data: dict):
    # WRONG: Business logic in route
    if data["salary_min"] < 0:
        raise ValueError("Invalid salary")
    # Should delegate to manager
```

#### ✅ CORRECT: Route delegates to core layer
```python
# api/routes/tracking/jobs.py
@router.post("")
async def track_job(data: dict, user_id: str = Depends(get_current_user_id)):
    # CORRECT: Delegate to manager
    return await job_tracking_manager.track_job(user_id, **data)

# core/job_tracking_manager.py
async def track_job(self, user_id: str, salary_min: int, ...):
    # Business logic here
    if salary_min < 0:
        raise ValidationException("Invalid salary")
```

#### ❌ WRONG: Direct database access in core managers
```python
# core/job_tracking_manager.py
async def get_job(self, job_id: str, user_id: str):
    # WRONG: Direct SQL in manager
    conn = await asyncpg.connect(...)
    result = await conn.fetch("SELECT * FROM user_jobs WHERE id = $1", job_id)
```

#### ✅ CORRECT: Core managers use DAO
```python
# core/job_tracking_manager.py
async def get_job(self, job_id: str, user_id: str):
    # CORRECT: Use DAO
    return await self.job_tracking_dao.get_by_id(job_id, user_id)
```

#### ❌ WRONG: Routes directly accessing DAO
```python
# api/routes/tracking/jobs.py
@router.get("/{job_id}")
async def get_job(job_id: str):
    # WRONG: Routes should NEVER access DAO directly
    return await job_tracking_dao.get_by_id(job_id)
```

#### ✅ CORRECT: Routes use Core layer
```python
# api/routes/tracking/jobs.py
@router.get("/{job_id}")
async def get_job(job_id: str, user_id: str = Depends(get_current_user_id)):
    # CORRECT: Routes MUST go through Core layer managers
    return await job_tracking_manager.get_job(job_id, user_id)
```

---

## Melting Architecture Overview

### File System Layout

```
src/melting/
├── core/                          # Business logic layer
│   ├── auth/                      # Authentication & sessions
│   │   ├── auth_manager.py        # Login, registration, password reset
│   │   ├── auth_middleware.py     # JWT validation middleware
│   │   ├── auth_config.py         # JWT secret configuration
│   │   ├── auth_utils.py          # Password hashing, validation
│   │   └── user_context.py        # Current user context (thread-local)
│   │
│   ├── llm/                       # LLM abstraction layer
│   │   ├── llm_manager.py         # Unified interface with quota, rate limiting
│   │   ├── langchain_wrapper.py   # LangChain compatibility wrapper
│   │   └── providers/             # Provider implementations (OpenAI, Anthropic)
│   │
│   ├── usage_tracking/            # API usage tracking & quotas
│   │   ├── base_usage_tracker.py  # Base class with shared CRUD
│   │   ├── apollo_usage_tracker.py    # Apollo (monthly quotas)
│   │   ├── gmail_usage_tracker.py     # Gmail (visibility only)
│   │   └── llm_usage_tracker.py       # LLM (daily quotas)
│   │
│   ├── dao/                       # Centralized data access layer (11 DAOs)
│   │   ├── base_dao.py            # BaseDAO with connection management
│   │   ├── companies_dao.py       # Global companies
│   │   ├── company_tracking_dao.py    # User's tracked companies
│   │   ├── job_tracking_dao.py        # User's tracked jobs
│   │   ├── contact_tracking_dao.py    # User's tracked contacts
│   │   ├── outreach_messages_dao.py   # Email messages
│   │   ├── outreach_templates_dao.py  # Email templates
│   │   ├── users_dao.py           # Users
│   │   ├── admin_dao.py           # Admin operations
│   │   ├── api_usage_dao.py       # API usage tracking
│   │   └── models.py              # Shared models
│   │
│   ├── utils/                     # Pure utilities (no I/O)
│   │   ├── datetime_utils.py      # Date parsing
│   │   ├── encryption.py          # Token encryption
│   │   └── jsonb_utils.py         # Dict transformation
│   │
│   ├── company_manager.py         # Company CRUD, enrichment, search
│   ├── company_tracking_manager.py    # User's tracked companies
│   ├── job_tracking_manager.py        # User's tracked jobs + workflow
│   ├── contact_relationship_manager.py # User's tracked contacts + outreach
│   ├── sequence_manager.py        # Outreach sequences
│   ├── template_manager.py        # Email template CRUD
│   ├── template_renderer.py       # Template variable rendering
│   ├── email_operations.py        # Email sending via Gmail
│   ├── user_manager.py            # User settings, resume, preferences
│   ├── admin_manager.py           # Admin user management, stats
│   ├── job_extractor.py           # Job extraction utilities (parsing + extracting job listings with LLM)
│   ├── llm_sanitizer.py           # Prompt injection protection
│   ├── exceptions.py              # Custom exception classes
│   └── config.py                  # Configuration
│
├── api/
│   ├── routes/                    # FastAPI endpoints
│   │   ├── auth.py                # Login, logout, password reset
│   │   ├── admin.py               # Applications, user management, stats
│   │   ├── users.py               # User settings, resume, usage
│   │   ├── companies.py           # Company search, enrichment, discovery
│   │   ├── tracking/              # User pipeline (tracked entities)
│   │   │   ├── companies.py       # Tracked companies
│   │   │   ├── jobs.py            # Tracked jobs + application workflow
│   │   │   └── contacts.py        # Tracked contacts + outreach
│   │   ├── sequences.py           # Outreach sequences
│   │   ├── outreach.py            # Templates, drafts, conversations
│   │   ├── gmail.py               # Gmail OAuth
│   │   ├── internal.py            # Scraper microservice webhooks
│   │   └── frontend.py            # SPA static file serving
│   │
│   └── servers/
│       └── main.py                # FastAPI application
│
├── connectors/                    # External API clients
│   ├── apollo_client.py           # Apollo.io (company/contact enrichment)
│   ├── gmail_client.py            # Gmail API (send/receive emails)
│   ├── gcs_client.py              # Google Cloud Storage (resume storage)
│   └── scraper_client.py          # Scraper microservice client
│
├── infra/                         # Infrastructure utilities
│   ├── database.py                # DB connection management
│   ├── pool_manager.py            # Connection pooling
│   ├── logging.py                 # Logging setup
│   ├── rate_limiter.py            # Inbound API rate limiting
│   ├── client_rate_limiter.py     # Outbound API rate limiting
│   ├── sse.py                     # Server-Sent Events
│   └── thread_pool.py             # Thread executor
│
├── tasks/                         # Scheduled background tasks
│   ├── scheduler.py               # APScheduler setup
│   └── sequence_processing.py     # Sequence step execution
│
├── mcp_server/                    # MCP server integration
│   ├── app.py                     # FastMCP application
│   ├── auth.py                    # MCP authentication (OAuth/dev mode)
│   ├── tools/                     # MCP tools by domain
│   │   ├── application_tools.py   # Auto-apply tools (extension control)
│   │   ├── job_tools.py           # Job management tools
│   │   ├── company_tools.py       # Company tools
│   │   ├── contact_tools.py       # Contact tools
│   │   ├── outreach_tools.py      # Email/outreach tools
│   │   └── user_tools.py          # User profile tools
│   └── models/                    # Response models for tools
│
└── infra/
    └── extension_websocket.py     # WebSocket handler for Chrome extension

extension/                         # Chrome Extension (Manifest V3)
├── manifest.json                  # Extension manifest
├── background.js                  # Service worker (WebSocket, command routing)
├── content.js                     # Content script (form extraction/filling)
├── popup/                         # Extension popup UI
│   ├── popup.html
│   ├── popup.js
│   └── popup.css
└── icons/                         # Extension icons

services/                          # Standalone microservices (GCE VMs)
└── scraper/                       # Job & news discovery service
    ├── main.py                    # FastAPI application
    ├── api/routes/                # Health, queue, scraping endpoints
    ├── connectors/                # ATS API clients (Greenhouse, Lever, Ashby, Dover, YC)
    ├── core/                      # Job queue, worker, smart routing
    └── scrapers/                  # Career page, startups.gallery, site crawl
```

**Key Architecture Notes:**
- **Route → Manager → DAO**: Simple 3-layer architecture:
  - Routes delegate to managers (no business logic in routes)
  - Managers contain all business logic and use DAOs for data access
  - DAOs handle all database operations
- **Domain Managers** (core layer):
  - `company_manager.py` - Company CRUD, enrichment, search, job/contact discovery
  - `company_tracking_manager.py` - User's tracked companies
  - `job_tracking_manager.py` - User's tracked jobs + application workflow
  - `contact_relationship_manager.py` - User's tracked contacts + outreach
  - `sequence_manager.py` - Outreach sequence management
  - `template_manager.py` - Email template CRUD
  - `user_manager.py` - User settings, resume, preferences
  - `admin_manager.py` - Admin operations
- **Centralized DAO**: All DAOs are in `core/dao/`
- **LLM Abstraction**: All LLM calls go through `core/llm/`:
  - `LLMManager` provides quota checking, rate limiting, usage tracking
  - See `src/melting/core/llm/README.md` for full documentation
- **External Clients**: API clients in `connectors/` (Apollo, Gmail, GCS, scraper)
- **Scraper Microservice**: Job and news discovery runs on a separate GCE VM:
  - Main app calls `connectors/scraper_client.py` → queues job → webhook callback with results
  - **Smart routing**: Microservice detects job board type and routes appropriately:
    - Greenhouse/Lever/Ashby/Dover/YC URLs → uses ATS APIs (fast, no browser)
    - Custom career pages → Playwright + LLM extraction
  - Job queue uses SQLite with WAL mode
  - See `services/README.md` for deployment and monitoring
- **Tasks**: Scheduled background jobs in `tasks/` (uses APScheduler)
- **Infrastructure** (`infra/`): Technical plumbing (DB, logging, pooling, rate limiting)
- **Rate Limiting**: Two systems:
  - `rate_limiter.py` = Inbound (protects our API via middleware)
  - `client_rate_limiter.py` = Outbound (protects us from third-party API limits)
- **Auto-Apply System**: Claude-controlled job application via Chrome extension:
  - MCP tools in `mcp_server/tools/application_tools.py`
  - `AutoApplyManager` (`core/auto_apply_manager.py`) orchestrates operations
  - WebSocket handler (`infra/extension_websocket.py`) connects to Chrome extension
  - Extension extracts forms, fills fields, submits applications
  - See `docs/AUTO_APPLY.md` for full architecture documentation

## Testing Strategy

**Important**: Tests use a separate database (`melting_test`) from development (`melting_db`). Run `./scripts/setup_test_database.sh` to create the test database.

### Test Structure

```
tests/
├── integration/                    # Integration tests (no server required)
│   ├── test_*_manager.py           # Manager tests
│   ├── test_*_dao.py               # DAO tests
│   ├── test_template_renderer.py
│   ├── test_auth_utils.py
│   ├── test_spa_routing.py
│   └── ...
├── conftest.py                     # Shared fixtures
└── run_tests.sh                    # Test runner script
```

### Running Tests

```bash
./tests/run_tests.sh                                              # All tests
./tests/run_tests.sh --integration                                # Integration tests
./tests/run_tests.sh --test test_companies_dao                    # Specific test file
./tests/run_tests.sh --test test_companies_dao:test_create        # Specific test function
./tests/run_tests.sh --coverage                                   # With coverage report
./tests/run_tests.sh --verbose --info-logs --test-output          # Debug mode
```

**Debugging failures**: Check `logs/test_server.log` for test errors.

---

### Circular Dependency Prevention

Use TYPE_CHECKING for type hints:

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from melting.core.company_manager import CompanyManager

class JobTrackingManager:
    def __init__(self, company_manager: Optional["CompanyManager"] = None):
        if company_manager is None:
            # Late import
            from melting.core.company_manager import company_manager
            company_manager = company_manager
        self.company_manager = company_manager
```

---

@AGENTS.md
