# Backend Patterns

## Layer Architecture

```
Routes → Managers → DAOs → PostgreSQL
  ↓         ↓         ↓
 Thin    Business   Data Access
 HTTP    Logic      (owns connections)
```

**Never skip layers.** Routes call managers, managers call DAOs.

## BaseDAO Pattern

All DAOs inherit from `BaseDAO` for automatic connection management. **DAOs return dicts** - managers convert to entity models.

```python
from melting.core.dao.base_dao import BaseDAO
from melting.core.utils.jsonb_utils import row_to_dict

class CompanyDAO(BaseDAO):
    async def get_by_id(self, company_id: str) -> dict | None:
        async def query(conn):
            row = await conn.fetchrow(
                "SELECT * FROM companies WHERE id = $1",
                company_id
            )
            return row_to_dict(row) if row else None

        return await self._execute_query(query, "Failed to fetch company")

# Module-level singleton
companies_dao = CompanyDAO()
```

### Key Methods

- `_execute_query(query_func, error_message)` - Single query with auto connection
- `_execute_in_transaction(tx_func, error_message)` - Atomic multi-query

### row_to_dict Utility

`melting/core/utils/jsonb_utils.py` provides `row_to_dict()` for type conversions:
- Converts asyncpg `Record` to dict
- Handles UUID → str conversion
- Handles datetime → ISO string
- Handles JSONB → Python dict/list

## Manager Pattern

Managers contain business logic, orchestrate DAOs.

```python
from melting.core.dao.companies_dao import companies_dao
from melting.core.exceptions import ResourceNotFoundException

class CompanyManager:
    async def get_company(self, company_id: str) -> dict:
        company = await companies_dao.get_by_id(company_id)
        if not company:
            raise ResourceNotFoundException(f"Company {company_id} not found")
        return company

# Module-level singleton
company_manager = CompanyManager()
```

## Route Pattern

Routes are thin HTTP handlers.

```python
from fastapi import APIRouter, Depends
from melting.core.auth.user_context import get_current_user_id
from melting.api.response_handler import handle_exceptions, ResponseHandler
from melting.core.company_manager import company_manager

router = APIRouter(prefix="/companies", tags=["companies"])

@router.get("/{company_id}")
@handle_exceptions
async def get_company(
    company_id: str,
    user_id: str = Depends(get_current_user_id),
):
    company = await company_manager.get_company(company_id)
    return ResponseHandler.success(company)
```

## Exception Hierarchy

All in `melting/core/exceptions.py`:

| Exception | HTTP | Use Case |
|-----------|------|----------|
| `ValidationException` | 400 | Invalid input |
| `AuthenticationException` | 401 | Not logged in |
| `AuthorizationException` | 403 | No permission |
| `ResourceNotFoundException` | 404 | Entity not found |
| `RateLimitException` | 429 | Too many requests |
| `ExternalServiceAuthException` | 400 | External auth required (e.g., Gmail reauth) |
| `SystemOperationException` | 500 | DB/external failure |
| `SystemConfigurationException` | 500 | Missing config |
| `DataIntegrityException` | 500 | Data corruption/inconsistency |

## Response Handler

The `@handle_exceptions` decorator converts exceptions to HTTP responses.

```python
from melting.api.response_handler import handle_exceptions, ResponseHandler

@router.post("")
@handle_exceptions
async def create_company(data: CreateCompanyRequest):
    company = await company_manager.create(data)
    return ResponseHandler.success(company, "Company created")
```

## Singleton Pattern

DAOs and managers are module-level singletons:

```python
# End of companies_dao.py
companies_dao = CompanyDAO()

# End of company_manager.py
company_manager = CompanyManager()

# In routes - import and use directly
from melting.core.company_manager import company_manager
```

## SQL Safety

Use parameterized queries only:

```python
# CORRECT - parameterized
await conn.fetchrow("SELECT * FROM users WHERE id = $1", user_id)

# WRONG - SQL injection risk
await conn.fetchrow(f"SELECT * FROM users WHERE id = '{user_id}'")
```

## Event Bus Pattern

Domain managers emit typed events for cross-domain side effects instead of importing other managers directly. The event bus lives in `core/events.py`, handler wiring in `core/event_subscriptions.py`.

```python
# In a manager — emit an event instead of calling task_manager
from melting.core.events import JobTracked, event_bus

async def track_job(self, user_id, job_id, ...):
    result = await self.job_tracking_dao.create(...)
    await event_bus.emit(JobTracked(
        user_id=user_id, job_id=job_id,
        company_id=company_id, job_title=title, company_name=name,
    ))
    return result
```

**Key rules:**
- Events are frozen dataclasses defined in `core/events.py`
- Handlers are registered at app startup in `core/event_subscriptions.py`
- Events are awaited in the caller's context (same transaction, not background)
- If a handler raises, the exception propagates to the emitting manager
- Managers should NOT import `task_manager` — emit events and let `event_subscriptions.py` handle the wiring
- Only `event_subscriptions.py`, routes (`tasks.py`), and MCP tools (`task_tools.py`) should import `task_manager`

## Rules Summary

- Routes contain NO business logic
- Routes NEVER access DAOs directly
- Managers use DAOs for data access
- DAOs contain NO business logic
- Managers emit events for cross-domain side effects (don't import task_manager)
- All methods are async
- No fallbacks or silent defaults
