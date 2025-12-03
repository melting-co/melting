# Server Logs

Check server logs when debugging issues during local development.

## Log Files

| Log File | Purpose | When to Check |
|----------|---------|---------------|
| `logs/server.log` | Dev server (manual testing, frontend issues) | Local development, UI testing |
| `logs/test_server.log` | Test server (pytest) | When tests fail |

## Quick Commands

### View Recent Errors (Dev Server)

```bash
# Last 100 lines
tail -100 logs/server.log

# Search for errors/exceptions
grep -i "error\|exception\|traceback" logs/server.log | tail -50

# Watch logs in real-time while testing
tail -f logs/server.log
```

### View Recent Errors (Test Server)

```bash
tail -100 logs/test_server.log
grep -i "error\|exception\|traceback" logs/test_server.log | tail -50
```

## What to Look For

### Stack Traces
Look for Python tracebacks - they show the exact file and line where errors occur:
```
Traceback (most recent call last):
  File "/path/to/file.py", line 123, in function_name
    some_code()
SomeException: Error message here
```

### HTTP Errors
Look for 4xx/5xx status codes:
```bash
grep -E "\" [45][0-9]{2} " logs/server.log | tail -20
```

### Database Errors
```bash
grep -i "asyncpg\|database\|sql\|connection" logs/server.log | tail -30
```

### Specific Endpoint Issues
```bash
# Find requests to a specific endpoint
grep "/api/jobs" logs/server.log | tail -20

# Find POST requests
grep "POST" logs/server.log | tail -20
```

## Debugging Workflow

1. **Reproduce the issue** in the browser/frontend
2. **Check the logs immediately** - errors are at the end:
   ```bash
   tail -50 logs/server.log
   ```
3. **Search for the endpoint** that failed:
   ```bash
   grep "/api/endpoint-name" logs/server.log | tail -10
   ```
4. **Find the traceback** near that request
5. **Check the file:line** mentioned in the traceback

## Log Format

Logs typically include:
- Timestamp
- Log level (INFO, WARNING, ERROR)
- Module/component name
- Message
- For HTTP: method, path, status code, response time

## Common Issues

### Log file doesn't exist
The dev server creates `logs/server.log` when started. Make sure the server is running:
```bash
# Start the dev server
./scripts/run_dev.sh
```

### Log file is too large
```bash
# Check size
ls -lh logs/server.log

# Clear the log (if needed)
> logs/server.log
```

### Can't find the error
1. Make sure you're checking the right log file (server.log vs test_server.log)
2. Reproduce the issue again and immediately check the end of the log
3. The error might be in the frontend - check browser console too

## Starting Fresh

If you want to start with clean logs:
```bash
# Clear dev server log
> logs/server.log

# Clear test server log
> logs/test_server.log
```

Then reproduce the issue - the log will only contain relevant entries.
