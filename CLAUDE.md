# Melting.io - Claude Development Guidelines

You are an expert senior engineer working on Melting.io, a job search automation platform. Follow the architecture and coding guidelines below.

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
```python
# WRONG - silently ignores errors
try:
    result = risky_operation()
except Exception:
    pass  # Swallows the error!

# CORRECT - convert to SystemOperationException and fail fast
try:
    result = risky_operation()
except Exception as e:
    raise SystemOperationException(f"Operation failed", e)
```

**Key principle: If an operation fails, the code should fail fast and clearly - not pretend it succeeded.**

---

## Development Process

Plan → implement → test:
1. Provide a refactoring plan before refactoring
2. When approved, write the code
3. Run tests
4. Repeat for bug passes

---

## Database Migration Guidelines - DUAL SYSTEM

Melting.io uses the DataLinx dual-system approach for database schema management:

### Two Separate Systems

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

**ALWAYS CHECK `logs/server.log` FOR ERRORS!**
- This file contains ALL logs: application errors, debug information, AND HTTP requests
- When tests fail or issues occur, ALWAYS check logs/server.log FIRST
- Contains detailed error traces, initialization logs, and HTTP access logs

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

### All API endpoints MUST return consistent response format:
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

This convention ensures consistent error handling across all APIs and proper frontend updates.

---

## STRICT ARCHITECTURE LAYERS - MUST FOLLOW

### 🔴 CRITICAL: All I/O is Async
**This application uses async/await for ALL I/O operations. NO synchronous database calls, file operations, or network requests.**
- All database operations MUST use async methods (asyncpg)
- All file operations MUST use aiofiles or async wrappers
- All HTTP requests MUST use httpx (never requests)
- All API routes MUST be async functions
- Manager and DAO methods handling I/O MUST be async

### Layer Definitions and Boundaries

Melting.io follows a strict layered architecture. **NEVER violate these boundaries:**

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
│  Business Logic (core/)                             │
│  - Domain managers (jobs, contacts, messages, etc.) │
│  - Services (auth, validation)                      │
│  - Domain models and exceptions                     │
│  - NO direct HTTP handling                          │
│  - NO direct database queries                       │
│  ↓ Uses DAOs for data access ↓                      │
├─────────────────────────────────────────────────────┤
│                      DAO LAYER                       │
│  Data Access Objects (within each domain)           │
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
- **MUST**: Use managers pattern
- **MUST**: Validate business rules
- **MUST**: Use DAOs for all data access
- **NEVER**: Import from api/routes
- **NEVER**: Handle HTTP directly
- **NEVER**: Execute raw SQL

#### DAO Layer (within each domain)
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
**API Routes and Agent Tools MUST NEVER call the DAO layer directly. They MUST go through the Manager layer.**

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

#### ✅ CORRECT: Route delegates to manager
```python
# api/routes/jobs.py
@router.post("/jobs/search")
async def search_jobs(data: dict):
    # CORRECT: Delegate to manager
    return await job_manager.search_jobs(**data)

# core/jobs/job_manager.py
async def search_jobs(self, salary_min: int, ...):
    # Business logic here
    if salary_min < 0:
        raise ValidationException("Invalid salary")
```

#### ❌ WRONG: Direct database access in manager
```python
# core/jobs/job_manager.py
async def get_job(self, id: str):
    # WRONG: Direct SQL in manager
    conn = await asyncpg.connect(...)
    result = await conn.fetch("SELECT * FROM jobs WHERE id = $1", id)
```

#### ✅ CORRECT: Manager uses DAO
```python
# core/jobs/job_manager.py
async def get_job(self, id: str):
    # CORRECT: Use DAO
    return await jobs_dao.get_by_id(id)
```

#### ❌ WRONG: Routes or Agent Tools directly accessing DAO
```python
# api/routes/jobs.py or agents/tools/job_tools.py
@router.get("/jobs/{id}")
async def get_job(id: str):
    # WRONG: Routes/Tools should NEVER access DAO directly
    return await jobs_dao.get_by_id(id)
```

#### ✅ CORRECT: Routes/Tools use Manager layer
```python
# api/routes/jobs.py or agents/tools/job_tools.py
@router.get("/jobs/{id}")
async def get_job(id: str):
    # CORRECT: Routes/Tools MUST go through Manager
    return await job_manager.get_job(id)
```

---

## Melting.io Architecture Overview

### Domain-Driven Organization

**CRITICAL**: Melting.io uses domain-driven file organization, NOT layer-driven organization.

```
src/melting/
├── core/
│   ├── jobs/                # 🎯 Jobs domain
│   │   ├── __init__.py
│   │   ├── job_manager.py
│   │   ├── jobs_dao.py
│   │   └── models.py
│   │
│   ├── contacts/            # 👥 Contacts domain
│   │   ├── __init__.py
│   │   ├── contact_manager.py
│   │   ├── contacts_dao.py
│   │   └── models.py
│   │
│   ├── companies/           # 🏢 Companies domain
│   │   ├── __init__.py
│   │   ├── company_manager.py
│   │   ├── companies_dao.py
│   │   └── models.py
│   │
│   ├── messages/            # ✉️ Messages domain
│   │   ├── __init__.py
│   │   ├── message_manager.py
│   │   ├── emails_dao.py
│   │   └── models.py
│   │
│   └── rate_limiting/       # ⏱️ Rate limiting (cross-domain)
│       ├── __init__.py
│       ├── rate_limit_manager.py
│       ├── rate_limits_dao.py
│       └── api_usage_dao.py
```

### Key Domains

1. **Jobs Domain** (`core/jobs/`)
   - Job search and matching
   - Job listings management
   - Search parameter handling

2. **Contacts Domain** (`core/contacts/`)
   - Contact discovery via Apollo.io
   - Contact caching (DB-first strategy)
   - Hiring manager search

3. **Companies Domain** (`core/companies/`)
   - Company information management
   - Job scraping coordination
   - Company research

4. **Messages Domain** (`core/messages/`)
   - Email drafting with GPT-4
   - Email tracking
   - Resume advice

5. **Tracking Domain** (`core/tracking/`)
   - Application pipeline management
   - Kanban-style tracking
   - Status updates

6. **Rate Limiting Domain** (`core/rate_limiting/`)
   - Apollo API rate limiting
   - OpenAI usage tracking
   - Cost management

---

## Cost Management - CRITICAL

### Apollo.io Caching Strategy

**ALWAYS check database FIRST before calling Apollo API!**

Apollo credits are expensive ($0.50-$1.00 per contact). We use aggressive caching:

```python
# ✅ CORRECT: Check DB first
async def search_contacts(user_id, company_id, positions):
    # Step 1: Check database cache
    cached = await contacts_dao.find_by_company_and_positions(
        company_id, positions
    )

    if cached:
        return {"contacts": cached, "source": "cache", "api_call_made": False}

    # Step 2: Check rate limit
    if not await rate_limit_manager.check_limit(user_id, 'apollo'):
        raise ValidationException("Daily Apollo API limit reached")

    # Step 3: Call Apollo API (only if not cached)
    results = await apollo_client.search_contacts(...)

    # Step 4: Cache results permanently
    await contacts_dao.bulk_create(results)

    return {"contacts": results, "source": "apollo_api", "api_call_made": True}
```

**Expected savings: 80-90% reduction in API calls**

### Rate Limiting

Default limits (MVP):
- **Apollo API**: 10 contact searches per day per user
- **OpenAI**: 100 chat messages per day per user

All API calls are tracked in `api_usage` table for cost monitoring.

---

## Testing Strategy

### Module Tests (pytest)

Module tests test individual domains without requiring a running server:

```python
# tests/module/test_job_manager.py
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_search_jobs():
    """Test job search functionality"""

    # Mock the DAO
    with patch('melting.core.jobs.jobs_dao.jobs_dao') as mock_dao:
        mock_dao.search = AsyncMock(return_value=[
            {"id": "1", "title": "Backend Engineer", "company": "Stripe"}
        ])

        # Test manager
        from melting.core.jobs import job_manager
        results = await job_manager.search_jobs(title="Backend")

        assert len(results) == 1
        assert results[0]["title"] == "Backend Engineer"
```

### E2E Tests

E2E tests test complete workflows with a running server:

```python
# tests/e2e_tests/test_job_workflow.py
async def test_job_search_workflow(test_runner):
    """Test complete job search workflow"""

    # Search for jobs
    response = await test_runner.authenticated_client.get(
        f"{test_runner.base_url}/api/jobs/search?title=Backend"
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert len(data["data"]["jobs"]) > 0
```

### Test Running

```bash
# Run all tests
./tests/run_tests.sh

# Run module tests only
./tests/run_tests.sh --type module

# Run specific test
./tests/run_tests.sh --test test_job_manager:test_search_jobs
```

---

## Agent Architecture

Melting.io uses specialized agents for different tabs:

1. **Job Finder Agent** (`agents/job_finder_agent.py`)
   - Parses user input to extract job search criteria
   - Fills Jobs Tab form fields
   - Executes job searches

2. **Lead Generator Agent** (`agents/lead_generator_agent.py`)
   - Finds hiring managers at target companies
   - Uses Apollo.io with caching
   - Respects rate limits

3. **Company Research Agent** (`agents/company_research_agent.py`)
   - Researches companies with web scraping + LLM
   - Aggregates all data for a company

4. **Message Drafter Agent** (`agents/message_drafter_agent.py`)
   - Drafts personalized emails with GPT-4
   - Provides resume optimization advice

5. **Tracking Agent** (`agents/tracking_agent.py`)
   - Manages application pipeline
   - Provides analytics

### Agent Tool Pattern

Agent tools MUST go through managers, NEVER directly to DAOs:

```python
# ✅ CORRECT: Tool calls manager
from langchain.tools import tool
from melting.core.jobs import job_manager

@tool
async def search_jobs_tool(title: str, location: str) -> str:
    """Search for jobs matching criteria"""
    jobs = await job_manager.search_jobs(title=title, location=location)
    return format_jobs(jobs)

# ❌ WRONG: Tool calls DAO directly
@tool
async def search_jobs_tool(title: str, location: str) -> str:
    # WRONG - bypasses business logic!
    jobs = await jobs_dao.search(title=title, location=location)
    return format_jobs(jobs)
```

---

## File Storage Strategy

### PostgreSQL vs S3 Decision

**Store in PostgreSQL:**
- All structured data (users, jobs, companies, contacts, etc.)
- Resume **text** (extracted from PDF for search)
- Email bodies, job descriptions
- Conversation history

**Store in S3:**
- Resume **files** (PDF/DOCX originals)
- Company logos (future)
- Email attachments (future)

### Why S3 for Files?

- **99% cheaper** than database storage ($0.023/GB vs ~$7/GB)
- **Unlimited scale** (no database bloat)
- **Fast delivery** with signed URLs
- **FREE for MVP** (AWS free tier: 5GB + 20K requests/month)

### Resume Upload Flow

```
1. User uploads resume.pdf
2. Backend validates (< 5MB, PDF/DOCX only)
3. Extract text using PyPDF2 for searching
4. Upload file to S3: s3://melting-resumes/users/{user_id}/resume.pdf
5. Store in database:
   - resume_text (for full-text search)
   - resume_file_url (S3 URL)
   - resume_file_name
6. Return success
```

---

## Import Patterns

### Always Use Absolute Imports

```python
# ✅ GOOD - Absolute imports
from melting.core.jobs import job_manager
from melting.core.contacts import contact_manager
from melting.core.exceptions import ValidationException

# ❌ BAD - Relative imports (except in __init__.py)
from ..jobs import job_manager
from ...core.exceptions import ValidationException
```

### Import from Package When Possible

```python
# ✅ GOOD - Import from package
from melting.core.jobs import JobManager, job_manager

# ❌ VERBOSE - Import from module (but still works)
from melting.core.jobs.job_manager import JobManager, job_manager
```

### Circular Dependency Prevention

Use TYPE_CHECKING for type hints:

```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from melting.core.contacts import ContactManager

class JobManager:
    def __init__(self, contact_manager: Optional["ContactManager"] = None):
        if contact_manager is None:
            # Late import
            from melting.core.contacts import contact_manager
            contact_manager = contact_manager
        self.contact_manager = contact_manager
```

---

## Summary of Key Principles

### Architecture
✅ Domain-driven organization (jobs/, contacts/, etc.)
✅ Strict layering: API → Manager → DAO → Storage
✅ All I/O is async
✅ Routes/Tools NEVER access DAO directly

### Cost Management
✅ Check database BEFORE calling Apollo API
✅ Rate limit all external API calls
✅ Track all API usage for cost monitoring
✅ Use S3 for files, PostgreSQL for structured data

### Error Handling
✅ Fail fast with clear errors
✅ No fallbacks or default values
✅ Generic user messages, detailed logs
✅ Pass exception to SystemOperationException

### Testing
✅ Module tests with pytest
✅ E2E tests for workflows
✅ Mock external APIs to save costs

### Code Quality
✅ Verify before coding (check method names!)
✅ Use async/await for all I/O
✅ Follow consistent response format
✅ One migration file per version

**Build quality, cost-effective, maintainable code!** 🚀
