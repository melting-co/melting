# API Endpoints Guide

> Routes handle HTTP and delegate to managers. They contain NO business logic.

---

## Layer Position

```
HTTP Request → Route → Manager → DAO
```

**Key Rules:** Use `@handle_exceptions()` | Delegate to managers | All routes async | Return `{"status": "success", ...}`

---

## Basic Route Structure

```python
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from melting.core.auth.request_context import RequestContext
from melting.core.auth.user_context import get_current_user
from melting.api.response_handler import handle_exceptions

router = APIRouter()

class CreateJobRequest(BaseModel):
    company_id: str
    title: str

@handle_exceptions()
@router.post("")
async def create_job(
    request: CreateJobRequest,
    current_user: RequestContext = Depends(get_current_user)
) -> Dict[str, Any]:
    manager = get_job_manager()
    job = await manager.create_job(**request.model_dump())
    return {"status": "success", "message": "Created", "data": job}
```

---

## Exception Mapping

| Exception | HTTP Status |
|-----------|-------------|
| `ValidationException` | 400 |
| `AuthenticationException` | 401 |
| `AuthorizationException` | 403 |
| `ResourceNotFoundException` | 404 |
| `RateLimitException` | 429 |
| `SystemOperationException` | 500 |

Let exceptions bubble up - `@handle_exceptions()` converts them to proper HTTP responses.

---

## Response Format

```python
# Success
return {"status": "success", "message": "Done", "data": {...}}

# Errors handled by decorator automatically
```

---

## Common Patterns

### CRUD

```python
@handle_exceptions()
@router.get("/{id}")
async def get_item(id: str, current_user: RequestContext = Depends(get_current_user)):
    return {"status": "success", "data": await get_manager().get_item(id)}

@handle_exceptions()
@router.post("")
async def create_item(request: CreateRequest, current_user: RequestContext = Depends(get_current_user)):
    return {"status": "success", "data": await get_manager().create(**request.model_dump())}

@handle_exceptions()
@router.put("/{id}")
async def update_item(id: str, request: UpdateRequest, current_user: RequestContext = Depends(get_current_user)):
    return {"status": "success", "data": await get_manager().update(id, **request.model_dump(exclude_unset=True))}

@handle_exceptions()
@router.delete("/{id}")
async def delete_item(id: str, current_user: RequestContext = Depends(get_current_user)):
    await get_manager().delete(id)
    return {"status": "success", "message": "Deleted"}
```

### Query Parameters

```python
@handle_exceptions()
@router.get("/search")
async def search(title: Optional[str] = None, limit: int = 100, current_user: RequestContext = Depends(get_current_user)):
    return {"status": "success", "data": await get_manager().search(title=title, limit=limit)}
```

---

## Router Registration

Routers are registered in `main.py` with their prefixes:

```python
# In main.py
app.include_router(auth.router, prefix="/api/auth")
app.include_router(companies.router, prefix="/api/companies")
app.include_router(tracking_jobs.router, prefix="/api/tracking/jobs")
```

The full path is: `main.py prefix` + `route path`. Example: `/api/auth` + `/login` = `/api/auth/login`

Always verify full path by checking `main.py`.

---

## Anti-Patterns

```python
# WRONG: Business logic in route
if request.salary_min > request.salary_max:
    raise ValidationException("Invalid")  # Belongs in manager

# WRONG: Direct DAO access
return await jobs_dao.get_by_id(id)  # Use manager

# WRONG: Catching exceptions
try:
    job = await manager.get_job(id)
except Exception:
    return {"status": "failed"}  # Let decorator handle it
```

---

## Checklist

- [ ] Uses `@handle_exceptions()`
- [ ] Route is async
- [ ] Delegates to manager
- [ ] Uses `Depends(get_current_user)`
- [ ] Returns `{"status": "success", ...}`
- [ ] Registered in `main.py`
