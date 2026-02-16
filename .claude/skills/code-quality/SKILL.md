---
name: code-quality
description: Code quality guidelines and anti-patterns. Use whenever writing, reviewing, or modifying Python code.
---

# Code Quality Guidelines

STARTER_CHARACTER = 🛡️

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

### ❌ NEVER: isinstance/hasattr with else fallbacks

```python
# WRONG - masks type errors
if isinstance(config, dict):
    return config['value']
else:
    return config  # Fallback masks wrong type

# CORRECT - expect the right type
return config['value']  # Will fail clearly if not a dict
```

### ❌ NEVER: dict.get() with default values

```python
# WRONG - masks missing keys
value = config.get('key', 'default')  # Hides missing config

# CORRECT - fail fast on missing keys
value = config['key']  # Raises KeyError if missing
```

### ❌ NEVER: Swallowed exceptions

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

### ❌ NEVER: Multiple key attempts

```python
# WRONG - trying different keys masks schema problems
value = data.get('id') or data.get('_id') or data.get('ID')

# CORRECT - use the ONE correct key
value = data['id']  # Clear error if schema is wrong
```

## Layer Violations

**Call chain: Routes → Managers → DAOs → PostgreSQL. NEVER skip layers.**

### ❌ WRONG: Routes accessing DAO directly

```python
# api/routes/students.py
@router.get("/{student_id}")
async def get_student(student_id: UUID):
    return await student_dao.get_by_id(student_id)  # WRONG
```

### ✅ CORRECT: Routes use managers

```python
@router.get("/{student_id}")
async def get_student(
    student_id: UUID,
    ctx: StudentContext = Depends(get_student_context),
):
    return await student_manager.get_student(student_id)  # CORRECT
```

### ❌ WRONG: Business logic in routes

```python
@router.post("")
async def create_observation(data: CreateObservation):
    if len(data.content) < 10:  # WRONG - business logic in route
        raise ValidationException("Content too short")
    return await observation_dao.create(data)
```

### ✅ CORRECT: Routes delegate to managers

```python
# Route delegates
@router.post("")
async def create_observation(
    data: CreateObservation,
    ctx: StudentContext = Depends(require_permission(Permission.ADD_OBSERVATIONS)),
):
    return await observation_manager.create(ctx.student_id, ctx.user_id, data)

# Manager contains business logic
async def create(self, student_id: UUID, author_id: str, data: CreateObservation):
    if len(data.content) < 10:
        raise ValidationException("Content too short")
    return await observation_dao.create(...)
```

### ❌ WRONG: Direct SQL in managers

```python
async def get_student(self, student_id: UUID):
    conn = await asyncpg.connect(...)  # WRONG - direct SQL in manager
    result = await conn.fetch("SELECT * FROM students WHERE id = $1", student_id)
```

### ✅ CORRECT: Managers use DAOs

```python
async def get_student(self, student_id: UUID):
    student = await student_dao.get_by_id(student_id)  # CORRECT
    if not student:
        raise ResourceNotFoundException(f"Student {student_id} not found")
    return student
```

## Async Everywhere

**All I/O operations MUST be async.**

```python
# WRONG - sync operation blocks event loop
def get_student(student_id: UUID):  # Missing async!
    ...

# CORRECT
async def get_student(student_id: UUID):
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
    raise SystemOperationException("Failed to save observation", e)
```

## Comments

**Comments should be minimal and concise. No verbose explanations unless explicitly requested.**

- Prefer self-documenting code over comments
- If code needs a comment to be understood, consider refactoring first
- Never add decorative comments, section dividers, or redundant explanations
- Docstrings: one line if possible, only add detail when truly necessary

```python
# WRONG - verbose, redundant
# This function retrieves a student from the database by their unique identifier.
# It first checks if the student exists, and if not, raises an exception.
# Returns the student object if found.
async def get_student(self, student_id: UUID) -> Student:
    ...

# CORRECT - let the code speak
async def get_student(self, student_id: UUID) -> Student:
    ...

# WRONG - decorative noise
# ============================================
# STUDENT OPERATIONS
# ============================================

# CORRECT - no section dividers needed
```

## Logging

**Always use `app_logger`:**

```python
# CORRECT
from melting.infra.logging import app_logger
app_logger.info("Observation created for student X")

# WRONG - don't create your own logger
from melting.infra.logging import setup_logger
logger = setup_logger(__name__)
```
