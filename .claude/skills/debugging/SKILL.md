---
name: debugging
description: Debugging patterns and troubleshooting. Use when investigating errors, test failures, or unexpected behavior. Also covers log analysis.
---

# Debugging

STARTER_CHARACTER = 🔍

## First Step: Check Logs

**Always check logs first before investigating code.**

| Log File | Purpose | When to Check |
|----------|---------|---------------|
| `logs/server.log` | Dev server | Local development, UI testing |
| `logs/test_server.log` | Test server | When tests fail |

### Quick Log Commands

```bash
# Last 100 lines
tail -100 logs/server.log

# Search for errors/exceptions
grep -i "error\|exception\|traceback" logs/server.log | tail -50

# Watch logs in real-time
tail -f logs/server.log

# Find HTTP errors (4xx/5xx)
grep -E "\" [45][0-9]{2} " logs/server.log | tail -20

# Database errors
grep -i "asyncpg\|database\|sql\|connection" logs/server.log | tail -30

# Specific endpoint
grep "/api/jobs" logs/server.log | tail -20
```

### Log Format

```
2026-02-05 10:30:45 | INFO     | melting.core.company_manager:get_company:42 - Company fetched
2026-02-05 10:30:46 | ERROR    | melting.core.dao.companies_dao:get_by_id:28 - Failed to fetch company
```

Format: `timestamp | LEVEL | module:function:line - message`

## Tracing Through Layers

Errors propagate: DAO → Manager → Route → Response

1. **Find the error in logs** - Look for ERROR or exception traces
2. **Identify the layer** - Which file/function failed?
3. **Check the call chain** - What called this function?

```
Route: GET /api/companies/123
  → company_manager.get_company(123)
    → companies_dao.get_by_id(123)
      → ERROR: connection failed
```

## Common Failure Modes

### Database Connection

```
asyncpg.exceptions.ConnectionDoesNotExistError
```
- Check DATABASE_URL in .env
- Check if database is running
- Check pool initialization in logs

### Missing Environment Variable

```
SystemConfigurationException: JWT_SECRET not configured
```
- Check .env file exists
- Check variable is set (not empty)
- Check Config.validate() output in startup logs

### Authentication Errors

```
AuthenticationException: Invalid or expired token
```
- Check JWT token present in Authorization header
- Check token not expired
- Verify JWT_SECRET matches between token generation and validation

### Not Found

```
ResourceNotFoundException: Company abc123 not found
```
- Verify the ID exists in database
- Check if correct table is being queried
- Check if UUID format is correct

## Debugging Tests

```bash
# Run single test with output
./tests/run_tests.sh --test test_companies_dao::test_create --verbose

# Full debug output
./tests/run_tests.sh --test test_name --info-logs --test-output

# Check test server logs after failure
tail -100 logs/test_server.log
```

## Adding Debug Logs

```python
from melting.infra.logging import app_logger

app_logger.debug(f"Processing company_id={company_id}")
app_logger.info(f"Company created: {company.id}")
app_logger.error(f"Failed to create company: {e}")
```

Debug logs only appear when DEBUG=true in .env.

## Quick Checks

| Symptom | Check |
|---------|-------|
| 500 error | logs/server.log for stack trace |
| 401 error | JWT token present? Expired? |
| 403 error | User permissions? |
| 404 error | Does entity exist? Correct ID format? |
| Connection error | DATABASE_URL? DB running? |
| Test failure | logs/test_server.log |

## Clear Logs (Fresh Start)

```bash
> logs/server.log      # Clear dev server log
> logs/test_server.log # Clear test server log
```

Then reproduce the issue - log will only contain relevant entries.

## Debugging Workflow

1. **Reproduce the issue** in browser/frontend
2. **Check logs immediately**:
   ```bash
   tail -50 logs/server.log
   ```
3. **Search for the endpoint** that failed:
   ```bash
   grep "/api/endpoint-name" logs/server.log | tail -10
   ```
4. **Find the traceback** near that request
5. **Check the file:line** mentioned in traceback
6. **Trace through layers**: Route → Manager → DAO
