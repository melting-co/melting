---
name: api-endpoints
description: FastAPI route patterns. Use when creating or modifying API endpoints, handling authentication, or defining request/response models.
---

# API Endpoints

STARTER_CHARACTER = 🌐

## Route Structure

Routes are thin - validate, authorize, delegate, respond:

```python
from fastapi import APIRouter, Depends

from melting.core.auth.user_context import get_current_user_id
from melting.core.company_manager import company_manager
from melting.core.exceptions import ValidationException
from melting.api.response_handler import handle_exceptions, ResponseHandler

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

## Authorization Pattern

Two levels of authorization:

| Concern | Module | Function |
|---------|--------|----------|
| Identity | `user_context.py` | `get_current_user_id()` |
| Ownership | Manager methods | Verify user owns resource |

### 1. Identity Only - Just need authenticated user

```python
from melting.core.auth.user_context import get_current_user_id

@router.get("/me/profile")
@handle_exceptions
async def get_profile(user_id: str = Depends(get_current_user_id)):
    return await user_manager.get_profile(user_id)
```

### 2. Resource Ownership - Need to own/track the resource

```python
@router.get("/tracking/jobs/{job_id}")
@handle_exceptions
async def get_tracked_job(
    job_id: str,
    user_id: str = Depends(get_current_user_id),
):
    # Manager verifies user tracks this job
    job = await job_tracking_manager.get_job(job_id, user_id)
    return ResponseHandler.success(job)
```

## Response Handler

Always use `@handle_exceptions` decorator and `ResponseHandler`:

```python
@router.post("/tracking/companies")
@handle_exceptions
async def track_company(
    data: TrackCompanyRequest,
    user_id: str = Depends(get_current_user_id),
):
    result = await company_tracking_manager.track_company(user_id, data.company_id)
    return ResponseHandler.success(result, "Company tracked")
```

## Pydantic Models

Define request/response models inline or in route files:

```python
from pydantic import BaseModel
from typing import Optional


class TrackCompanyRequest(BaseModel):
    company_id: str
    interest_level: str = "interested"
    notes: Optional[str] = None


class TrackCompanyResponse(BaseModel):
    id: str
    company_id: str
    interest_level: str
    notes: Optional[str]
    created_at: str
```

## Router Registration

Register routers in `src/melting/api/servers/main.py`:

```python
from melting.api.routes import companies

app.include_router(companies.router, prefix="/api")
```

Full path = main.py prefix + router prefix + route path.

**Always check the mount point in main.py before adding routes!**

## Rules

- Routes contain NO business logic
- Routes NEVER access DAOs directly (must go through managers)
- Always use `@handle_exceptions`
- Always verify router prefix in main.py
- All route handlers are async
