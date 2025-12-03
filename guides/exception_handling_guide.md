# Exception Handling Guide

> Fail fast with clear errors. Never swallow exceptions or provide fallbacks.

---

## Exception Types

| Exception | HTTP | Use Case |
|-----------|------|----------|
| `ValidationException` | 400 | Invalid user input |
| `AuthenticationException` | 401 | Not logged in, invalid credentials |
| `AuthorizationException` | 403 | Logged in but not permitted |
| `ResourceNotFoundException` | 404 | Item doesn't exist |
| `RateLimitException` | 429 | Too many requests |
| `SystemOperationException` | 500 | Internal errors (DB, API, I/O) |
| `SystemConfigurationException` | 500 | Missing config, bad setup |

---

## Basic Usage

```python
from melting.core.exceptions import ValidationException, SystemOperationException

# User input errors
if not title:
    raise ValidationException("Title is required")

# System errors - ALWAYS pass the original exception
try:
    result = await external_api.call()
except Exception as e:
    raise SystemOperationException("Failed to call external API", e)
```

---

## The Golden Rule: Pass the Original Exception

```python
# WRONG - loses stack trace
except Exception as e:
    raise SystemOperationException(f"Failed: {str(e)}")

# CORRECT - logs full stack trace automatically
except Exception as e:
    raise SystemOperationException("Failed to fetch data", e)
```

`SystemOperationException` automatically:
- Logs the full stack trace
- Sanitizes the message in production
- Preserves the original exception for debugging

---

## Exception Handling by Layer

### Routes
Let exceptions bubble up - `@handle_exceptions()` converts them:

```python
@handle_exceptions()
@router.get("/{id}")
async def get_item(id: str):
    return await manager.get_item(id)  # Exceptions become HTTP responses
```

### Managers
Raise appropriate exceptions, wrap unexpected ones:

```python
async def get_item(self, id: str):
    if not id:
        raise ValidationException("ID is required")

    item = await dao.get_by_id(id)
    if not item:
        raise ResourceNotFoundException(f"Item {id} not found")

    return item
```

### DAOs
BaseDAO wraps all exceptions automatically:

```python
# BaseDAO._execute_query handles this:
except Exception as e:
    raise SystemOperationException(error_message, e)
```

### Agent Tools
Return failed status, don't crash:

```python
try:
    result = await manager.do_something()
    return {"status": "success", "data": result}
except ValidationException as e:
    return {"status": "failed", "message": str(e)}
except Exception as e:
    app_logger.error(f"Tool failed: {e}", exc_info=True)
    return {"status": "failed", "message": "Operation failed"}
```

---

## Anti-Patterns

### Never Swallow Exceptions

```python
# WRONG - hides errors completely
try:
    result = do_something()
except Exception:
    pass

# WRONG - masks failure with default
try:
    data = fetch_data()
except Exception:
    data = {}  # Caller thinks it worked
```

### Never Use Fallbacks

```python
# WRONG - masks missing config
value = config.get('key', 'default')

# CORRECT - fail fast
value = config['key']  # Raises KeyError if missing
```

### Never Expose Internal Details

```python
# WRONG - leaks DB info to user
raise SystemOperationException(f"Query failed: {str(e)}")

# CORRECT - generic message, exception logged internally
raise SystemOperationException("Failed to save data", e)
```

### Never Try Multiple Keys

```python
# WRONG - masks schema problems
value = data.get('id') or data.get('_id') or data.get('ID')

# CORRECT - one correct key
value = data['id']
```

---

## When to Use Each Exception

```python
# ValidationException - user can fix it
raise ValidationException("Email format is invalid")
raise ValidationException("Salary min cannot exceed max")

# ResourceNotFoundException - item doesn't exist
raise ResourceNotFoundException(f"Company {id} not found")

# AuthenticationException - need to log in
raise AuthenticationException("Session expired")

# AuthorizationException - logged in but not allowed
raise AuthorizationException("Admin access required")

# SystemOperationException - internal failure
raise SystemOperationException("Database connection failed", e)
raise SystemOperationException("Failed to call Apollo API", e)
```

---

## Checklist

- [ ] User input errors → `ValidationException`
- [ ] Missing resources → `ResourceNotFoundException`
- [ ] System failures → `SystemOperationException` with original exception
- [ ] No fallbacks or default values
- [ ] No swallowed exceptions
- [ ] Error messages are generic (no SQL, no API keys)
