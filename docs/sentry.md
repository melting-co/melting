# Sentry Error Tracking

Production-only error tracking. Captures unhandled exceptions and performance data.

## Configuration

| Variable | Required | Description |
|----------|----------|-------------|
| `SENTRY_DSN` | Yes | From Settings → Projects → Client Keys |
| `ENVIRONMENT` | Yes | Must be `production` |
| `SENTRY_RELEASE` | No | Version tag (falls back to `GIT_SHA`) |

## Setup

1. Create project in [Sentry](https://sentry.io) (Python → FastAPI)
2. Copy DSN from **Settings → Projects → [Project] → Client Keys**
3. Set env vars:
   ```
   SENTRY_DSN=https://<key>@<org>.ingest.us.sentry.io/<project_id>
   ENVIRONMENT=production
   ```

## What Gets Captured

**Automatic:** Unhandled exceptions, performance traces (20% sampled)

**Explicit:** `SystemOperationException`, `DataIntegrityException`, unhandled exceptions in `@handle_exceptions`

**Not captured:** 4xx errors, validation errors, auth failures

## Troubleshooting

1. Check `ENVIRONMENT=production` is set
2. Verify DSN is correct (403 error = invalid project ID)
3. Test locally: `ENVIRONMENT=production ./scripts/run_dev_server.sh`

## Files

- `src/melting/infra/sentry.py` - SDK init and helpers
- `src/melting/api/response_handler.py` - Exception capture in `@handle_exceptions`
