# Sentry Error Tracking

Sentry captures unhandled exceptions and performance data from the Melting backend in production.

## Configuration

**Required environment variables:**

| Variable | Required | Description |
|----------|----------|-------------|
| `SENTRY_DSN` | Yes | Sentry project DSN (from Settings → Client Keys) |
| `ENVIRONMENT` | Yes | Must be `production` for Sentry to initialize |
| `SENTRY_RELEASE` | No | Release/version tag (falls back to `GIT_SHA`) |

Sentry is **production-only**. In development/test environments, `init_sentry()` returns `False` and all capture functions no-op.

## Setup

1. Create a project in [Sentry](https://sentry.io) (platform: Python → FastAPI)
2. Copy the DSN from **Settings → Projects → [Project] → Client Keys (DSN)**
3. Add to production environment:
   ```
   SENTRY_DSN=https://<key>@<org>.ingest.us.sentry.io/<project_id>
   ENVIRONMENT=production
   ```

## What Gets Captured

### Automatic (via FastAPI/Starlette integration)

- **Unhandled exceptions** - Any exception that bubbles up through the middleware stack
- **Performance transactions** - Every HTTP request (sampled at 20%)

### Explicit (via `capture_exception_with_context`)

The `@handle_exceptions` decorator and global exception handlers capture:

- `SystemOperationException`
- `DataIntegrityException`
- `SystemConfigurationException`
- Any unhandled `Exception` in routes

### Not Captured

- 4xx errors (400, 401, 403, 404) - Expected client errors
- `ValidationException` - Bad user input
- `AuthenticationException` / `AuthorizationException` - Auth failures

## Usage

### Automatic capture (preferred)

Just let exceptions propagate - the FastAPI integration handles it:

```python
@router.get("/items/{id}")
@handle_exceptions
async def get_item(id: str):
    item = await manager.get(id)  # If this raises, Sentry captures it
    return ResponseHandler.success(item)
```

### Manual capture with context

For cases where you catch and re-raise:

```python
from melting.infra.sentry import capture_exception_with_context

try:
    result = await external_service.call()
except Exception as exc:
    capture_exception_with_context(
        exc,
        function_name="call_external_service",
        path="/api/items",
        extra={"service": "external_api", "item_id": item_id}
    )
    raise
```

### User context

Associate errors with users (called in auth middleware):

```python
from melting.infra.sentry import set_user_context

set_user_context(user_id="abc123", email="user@example.com")
```

## Architecture

```
Request
   │
   ▼
Sentry ASGI Middleware (auto-instruments)
   │
   ├── Success ──► Transaction to Sentry (Performance tab)
   │
   └── Exception ──► Error event to Sentry (Issues tab)
                         │
                         ├── Stack trace
                         ├── Request data (headers, body)
                         ├── User context
                         ├── Environment tag
                         └── Release version
```

## Sentry Dashboard

- **Issues** - Errors grouped by type/message, with stack traces
- **Performance** - Request timing, slow endpoints, database queries
- **Releases** - Track which deploy introduced issues (requires `SENTRY_RELEASE`)

### Useful filters

```
environment:production          # Production only
is:unresolved                   # Open issues
firstSeen:-24h                  # New in last 24 hours
user.email:user@example.com     # Specific user's errors
```

## Troubleshooting

### Events not appearing

1. Check `ENVIRONMENT=production` is set
2. Check `SENTRY_DSN` is correct (get fresh DSN from Sentry dashboard)
3. Check logs for `[sentry] ERROR: Unexpected status code: 403` - means invalid project ID
4. Verify network connectivity to `*.ingest.us.sentry.io`

### Testing locally

Temporarily set `ENVIRONMENT=production` to enable Sentry locally:

```bash
ENVIRONMENT=production ./scripts/run_dev_server.sh
```

Then trigger an error and check the Sentry dashboard.

## Files

- `src/melting/infra/sentry.py` - SDK initialization and helpers
- `src/melting/api/response_handler.py` - Exception capture in `@handle_exceptions`
- `src/melting/api/servers/main.py` - Global exception handlers with capture
