# Code Quality Guidelines

These rules apply to ALL Python code changes. Violations cause bugs that are hard to debug.

## Verify Before Coding

**CRITICAL: Verify before making changes:**
- **CHECK method names**: Verify actual method names before calling them
- **CHECK signatures**: Verify if methods are async or sync
- **CHECK imports**: Ensure classes are imported before use
- **READ error messages**: They often suggest the fix
- **USE grep/read first**: Before assuming an API, search for its definition

## No Fallbacks or Backward Compatibility

- **NEVER add fallbacks, defaults, or backward compatibility unless explicitly requested**
- **Choose ONE implementation approach, not multiple options**
- **Let code fail fast with clear errors instead of silently falling back**
- **If a required config value is missing, throw an exception - do NOT provide a default**

## Dangerous Patterns to Avoid

### isinstance/hasattr with else fallbacks

```python
# WRONG - masks type errors
if isinstance(config, dict):
    return config['value']
else:
    return config  # Fallback masks wrong type

# CORRECT - expect the right type
return config['value']  # Will fail clearly if not a dict
```

### dict.get() with default values

```python
# WRONG - masks missing keys
value = config.get('key', 'default')  # Hides missing config

# CORRECT - fail fast on missing keys
value = config['key']  # Raises KeyError if missing
```

### Swallowed exceptions

**This is the most dangerous pattern - it hides real problems and makes debugging impossible.**

```python
# WRONG - silently ignores errors
try:
    result = risky_operation()
except Exception:
    pass  # Swallows the error

# WRONG - returns default values that mask failures
try:
    data = fetch_critical_data()
    return data
except Exception:
    return {}  # Caller thinks operation succeeded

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
    raise SystemOperationException("Operation failed", e)

# CORRECT - let specific exceptions bubble up
try:
    data = fetch_user_data(user_id)
except ValidationException:
    raise  # Let this bubble up
except Exception as e:
    raise SystemOperationException("Failed to fetch user data", e)
```

### Multiple key attempts

```python
# WRONG - trying different keys masks schema problems
value = data.get('id') or data.get('_id') or data.get('ID')

# CORRECT - use the ONE correct key
value = data['id']  # Clear error if schema is wrong
```

## Layer Violations

**Call chain: Routes -> Managers -> DAOs -> PostgreSQL. NEVER skip layers.**

```python
# WRONG: Routes accessing DAO directly
@router.get("/{id}")
async def get_item(id: str):
    return await item_dao.get_by_id(id)

# CORRECT: Routes use managers
@router.get("/{id}")
@handle_exceptions
async def get_item(id: str, user_id: str = Depends(get_current_user_id)):
    return ResponseHandler.success(await item_manager.get(id))

# WRONG: Business logic in routes
@router.post("")
async def create_item(data: CreateItem):
    if len(data.name) < 3:  # Business logic in route
        raise ValidationException("Name too short")

# CORRECT: Routes delegate, managers contain logic
@router.post("")
@handle_exceptions
async def create_item(data: CreateItem, user_id: str = Depends(get_current_user_id)):
    return ResponseHandler.success(await item_manager.create(user_id, data))

# WRONG: Direct SQL in managers
async def get_item(self, item_id: str):
    conn = await asyncpg.connect(...)
    result = await conn.fetch("SELECT * FROM items WHERE id = $1", item_id)

# CORRECT: Managers use DAOs
async def get_item(self, item_id: str):
    item = await item_dao.get_by_id(item_id)
    if not item:
        raise ResourceNotFoundException(f"Item {item_id} not found")
    return item
```

## Async Everywhere

**All I/O operations MUST be async.**

```python
# WRONG - sync operation blocks event loop
def get_item(item_id: str):  # Missing async!
    ...

# CORRECT
async def get_item(item_id: str):
    ...
```

## Security: Exception Handling

**NEVER include original exception details in user-facing error messages.**

```python
# WRONG - leaks internal details
except Exception as e:
    raise SystemOperationException(f"Database error: {str(e)}")

# CORRECT - generic message; pass exception for logging
except Exception as e:
    raise SystemOperationException("Failed to save item", e)
```

## Comments

**Comments should be minimal and concise. No verbose explanations unless explicitly requested.**

- Prefer self-documenting code over comments
- If code needs a comment to be understood, consider refactoring first
- Never add decorative comments, section dividers, or redundant explanations
- Docstrings: one line if possible, only add detail when truly necessary

## Logging

**Always use `app_logger`:**

```python
# CORRECT
from melting.infra.logging import app_logger
app_logger.info("Item created: {item_id}")

# WRONG - don't create your own logger
from melting.infra.logging import setup_logger
logger = setup_logger(__name__)
```

## Linters

Custom linters enforce these rules. Run all with:

```bash
./scripts/run_all_linters.sh        # All checks
./scripts/run_all_linters.sh --quick  # Skip slow security scanners
```

| Linter | Enforces |
|--------|----------|
| `lint_dao_usage.py` | Routes can't import DAOs; managers only import owned DAOs |
| `lint_module_boundaries.py` | Connectors/DAOs can't import managers; MCP tools can't import DAOs |
| `lint_sql_only_in_dao.py` | SQL queries only in `core/dao/` |
| `lint_sql_injection.py` | No string interpolation in SQL |
| `lint_async_hygiene.py` | Async function patterns |
| `lint_route_decorators.py` | Routes have `@handle_exceptions` |
| `lint_claude_principles.py` | CLAUDE.md anti-patterns (fallbacks, exception swallowing) |
| `lint_endpoint_coverage.py` | Endpoint test coverage checks |
