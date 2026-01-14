# Architecture Violations

This document tracks known architecture violations where layers contain concerns that should live elsewhere.

**Last Updated:** 2025-01-09

---

## Critical Violations

### 0. API Routes Calling Connectors Directly

**Files:**
- `src/melting/api/routes/gmail.py`
- `src/melting/api/routes/admin.py`

**Problem:** Routes are calling connectors directly instead of delegating to managers.

**gmail.py violations:**
```python
# Line 18 - module-level import
from melting.connectors.gmail_client import gmail_client

# Line ~122 - direct connector call
authorization_url = gmail_client.get_authorization_url(state)

# Line ~156 - direct connector call
tokens = await gmail_client.exchange_code_for_tokens(request.code)
```

**admin.py violations:**
```python
# Lines 286-298, 320-333 - inline imports and direct calls
from melting.connectors.scraper_client import scraper_client

if not scraper_client._is_configured():
    ...
jobs = await scraper_client.get_undelivered_results(...)
```

**Why it's wrong:**
- Routes should only handle HTTP concerns, not external API logic
- Business logic mixed with HTTP handling
- Can't reuse Gmail OAuth logic from other contexts
- Hard to test (requires mocking connectors in route tests)

**Expected pattern:**
```
Route → Manager → Connector (for external APIs)
Route → Manager → DAO (for database)
```

**Recommended fix:** Create or extend managers to wrap connector calls:

```python
# user_manager.py (or new gmail_auth_manager.py)
async def get_gmail_authorization_url(self, user_id: str) -> str:
    from melting.connectors.gmail_client import gmail_client
    state = self._create_oauth_state(user_id)
    return gmail_client.get_authorization_url(state)

async def connect_gmail_account(self, user_id: str, code: str) -> dict:
    from melting.connectors.gmail_client import gmail_client
    tokens = await gmail_client.exchange_code_for_tokens(code)
    await self.users_dao.update_gmail_tokens(user_id, tokens)
    return tokens

# gmail.py route - delegates to manager
@router.get("/authorize")
async def gmail_authorize():
    user = get_current_user()
    url = await user_manager.get_gmail_authorization_url(user.user_id)
    return {"authorization_url": url}
```

---

### 1. Core Layer Importing from API Layer

**File:** `src/melting/core/scraper_webhook_handler.py`

**Problem:** The webhook handler imports SSE publish functions from the API routes layer:

```python
# Lines 34, 84, 118, 189, 223, 273
from melting.api.routes.companies import publish_job_event
from melting.api.routes.companies import publish_job_enrich_event
from melting.api.routes.companies import publish_news_event
```

**Why it's wrong:**
- Violates strict layer boundaries: Core → API is forbidden
- Creates circular dependency: API routes import core managers, core imports back from routes
- SSE is a transport mechanism that belongs in API layer

**Call flow:**
```
webhooks.py (API) → scraper_webhook_handler.py (Core) → companies.py (API)
     │                        │                              │
     │                        └──────────────────────────────┘
     │                              ❌ VIOLATION
```

**Recommended fix:** Dependency injection - pass publish callback from API layer:

```python
# webhooks.py (API layer)
from melting.api.routes.companies import publish_job_event

await handle_career_scrape_result(
    company_id=payload.company_id,
    jobs=payload.jobs,
    on_complete=lambda event: publish_job_event(company_id, event),
)

# scraper_webhook_handler.py (Core layer)
async def handle_career_scrape_result(
    company_id: str,
    jobs: list,
    on_complete: Callable[[dict], Awaitable[None]],  # No import from API!
):
    # ... business logic ...
    await on_complete({"status": "success", "job_count": len(jobs)})
```

---

### 2. HTTP/Transport Concerns in Core Auth

**Files:**
- `src/melting/core/auth/auth_manager.py`
- `src/melting/core/auth/auth_middleware.py`
- `src/melting/core/auth/session_utils.py`

**Problems:**

| File | Line | Import/Usage | Issue |
|------|------|--------------|-------|
| auth_manager.py | 14, 34 | `HTTPBearer` from fastapi.security | FastAPI-specific security class |
| auth_middleware.py | 13-14 | `status`, `JSONResponse` from fastapi | HTTP status codes and responses |
| auth_middleware.py | 376-382 | `HTTPException` | FastAPI-specific exception |
| session_utils.py | 9, 18, 29, 48 | `Request` from fastapi | HTTP request object in function signatures |

**Why it's wrong:**
- Core layer should be transport-agnostic
- AuthManager can't be reused in CLI, workers, or batch jobs
- Business logic is coupled to FastAPI framework

**Recommended fix:**
- Core auth should work with strings (tokens, session IDs), not Request objects
- Raise domain exceptions (AuthenticationException, ForbiddenException), not HTTPException
- Extract HTTP concerns to API layer; pass extracted values to core

---

### 3. SSE Infrastructure Has Transport Concerns

**File:** `src/melting/core/infrastructure/sse.py`

**Problems:**

| Line | Import/Usage | Issue |
|------|--------------|-------|
| 8-9 | `Request`, `StreamingResponse` from fastapi | FastAPI-specific types |
| 103 | `create_response()` returns `StreamingResponse` | HTTP response in infrastructure |
| 132 | `request.is_disconnected()` | HTTP-specific behavior |
| 150-158 | HTTP headers (`Cache-Control`, etc.) | Transport details |

**Why it's wrong:**
- Infrastructure should be framework-agnostic where possible
- The queue/publish logic is fine; the response building should be in API layer

**Recommended fix:**
Split SSE into two parts:
1. **Core/Infrastructure:** Event queue management (`publish()`, `get_queued_events()`)
2. **API layer:** Convert queued events to `StreamingResponse`

---

### 4. Rate Limiter Middleware in Infrastructure

**File:** `src/melting/core/infrastructure/rate_limiter.py`

**Problems:**

| Line | Import/Usage | Issue |
|------|--------------|-------|
| 12-14 | `Request`, `JSONResponse`, `BaseHTTPMiddleware` | FastAPI/Starlette types |
| 244-259 | Returns `JSONResponse` with HTTP 429 | HTTP response building |

**Why it's problematic:**
- Rate limiting logic (checking limits) is fine for infrastructure
- HTTP response building (429, headers) should be in API layer

**Note:** This is in `infrastructure/` which is a gray area, but still violates the principle that core shouldn't know about HTTP responses.

---

## Minor Issues

### 5. API Response Format in Core Managers

**Files:**
- `src/melting/core/onboarding_manager.py` (line 512)
- `src/melting/core/auth/auth_manager.py` (line 345)

**Problem:** Returning `{"status": "success"}` pattern from core managers.

```python
# Core manager returning API-styled response
return {"status": "success", "message": "Password changed successfully"}
```

**Why it's suboptimal:**
- `{"status": "success"}` is an API response convention
- Core should return domain data, not HTTP-styled responses
- Makes return values unclear

**Recommended fix:** Return domain data or nothing; let API layer format responses.

---

### 6. Request Model Naming Convention

**Files:**
- `src/melting/core/job_lifecycle_manager.py` (lines 48-62)
- `src/melting/core/outreach/sequence_manager.py` (lines 109-132)

**Problem:** Pydantic models named `*Request` suggest HTTP concerns:
- `AddJobActivityRequest`
- `UpdateJobRequest`
- `CreateSequenceRequest`

**Recommendation:** Rename to `*Data` or `*Command` to clarify they're domain objects, not HTTP requests.

---

## Architecture Reference

```
┌─────────────────────────────────────────────────────────────────────┐
│                           API LAYER                                  │
│  - HTTP handling (Request, Response, HTTPException)                  │
│  - SSE response building (StreamingResponse)                         │
│  - Authentication middleware setup                                   │
│  - Response formatting ({"status": "success"})                       │
├─────────────────────────────────────────────────────────────────────┤
│                          CORE LAYER                                  │
│  - Business logic (managers)                                         │
│  - Domain exceptions (ValidationException, AuthenticationException)  │
│  - Domain models (Pydantic models for data, not HTTP)               │
│  - NO FastAPI imports (Request, Response, HTTPException)            │
│  - NO HTTP status codes                                              │
├─────────────────────────────────────────────────────────────────────┤
│                     INFRASTRUCTURE LAYER                             │
│  - Database connections                                              │
│  - Logging                                                           │
│  - Event queues (but NOT HTTP response building)                    │
│  - Rate limiting logic (but NOT HTTP 429 responses)                 │
├─────────────────────────────────────────────────────────────────────┤
│                          DAO LAYER                                   │
│  - Database queries                                                  │
│  - Transaction management                                            │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Priority Order for Fixes

1. **High:** `scraper_webhook_handler.py` - Actual import violation (core → api)
2. **High:** `gmail.py`, `admin.py` - Routes calling connectors directly
3. **Medium:** Auth layer HTTP coupling - Affects reusability
4. **Low:** SSE/Rate limiter in infrastructure - Gray area, works but impure
5. **Optional:** Response format patterns - Style issue, not functional
