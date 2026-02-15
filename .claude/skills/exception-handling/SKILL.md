---
name: exception-handling
description: Exception handling patterns. Use when handling errors, choosing which exception to raise, or implementing error recovery.
---

# Exception Handling

STARTER_CHARACTER = ⚠️

## Exception Hierarchy

```python
# melting/core/exceptions.py

ValidationException          # 400 - Invalid user input
AuthenticationException      # 401 - Invalid credentials, expired token
AuthorizationException       # 403 - Insufficient permissions
ResourceNotFoundException    # 404 - Entity doesn't exist
RateLimitException           # 429 - Too many requests
SystemOperationException     # 500 - Internal error (auto-logs, sanitizes)
SystemConfigurationException # 500 - Missing env vars
DataIntegrityException       # 500 - Data corruption
```

## Which Exception to Use

| Situation | Exception |
|-----------|-----------|
| Invalid request data | `ValidationException` |
| Bad credentials / expired token | `AuthenticationException` |
| User lacks permission | `AuthorizationException` |
| Entity not found | `ResourceNotFoundException` |
| Rate limit exceeded | `RateLimitException` |
| Database/external service failure | `SystemOperationException` |
| Missing config / env var | `SystemConfigurationException` |
| Data corruption | `DataIntegrityException` |

## Usage Examples

### Managers - Raise business exceptions

```python
async def get_company(self, company_id: str) -> dict:
    company = await companies_dao.get_by_id(company_id)
    if not company:
        raise ResourceNotFoundException(f"Company {company_id} not found")
    return company

async def track_company(self, user_id: str, company_id: str):
    company = await companies_dao.get_by_id(company_id)
    if not company:
        raise ResourceNotFoundException(f"Company {company_id} not found")

    return await company_tracking_dao.create(user_id, company_id)
```

### DAOs - Wrap in SystemOperationException

```python
async def get_by_id(self, company_id: str) -> dict | None:
    async def query(conn):
        row = await conn.fetchrow(
            "SELECT * FROM companies WHERE id = $1",
            company_id,
        )
        return row_to_dict(row) if row else None

    return await self._execute_query(query, "Failed to fetch company")
```

The `_execute_query` method automatically wraps exceptions in `SystemOperationException`.

### Connectors - Wrap external failures

```python
async def enrich_company(self, domain: str) -> dict:
    try:
        result = await self.apollo_client.get_company(domain)
        return result
    except Exception as e:
        raise SystemOperationException("Failed to enrich company", e)
```

## Security: Never Expose Internal Details

```python
# WRONG - leaks internal details
except Exception as e:
    raise SystemOperationException(f"Database error: {str(e)}")

# CORRECT - generic message, exception passed for logging
except Exception as e:
    raise SystemOperationException("Failed to save contact", e)
```

Passing the original exception as the second parameter logs the full stack trace to `logs/server.log` while only showing the generic message to the user.

## Let Exceptions Bubble

Don't catch exceptions just to re-raise them:

```python
# WRONG - pointless catch
try:
    company = await company_manager.get_company(company_id)
except ResourceNotFoundException:
    raise  # Just let it bubble

# CORRECT - let it bubble naturally
company = await company_manager.get_company(company_id)
```

Only catch when you need to:
- Convert to a different exception type
- Add context before re-raising
- Handle and recover
