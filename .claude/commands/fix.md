# Fix Bug or Error

Analyze and fix a specific bug or error message.

**Usage:** `/fix <error message or bug description>`

## Debugging Workflow

### Step 1: Parse the Error

Analyze the error message or bug description provided in `$ARGUMENTS`:
- What type of error is it? (Python exception, HTTP error, validation error, etc.)
- What component is affected? (API, database, frontend, agent, etc.)
- Is there a file path or line number mentioned?

### Step 2: Check Server Logs

**CRITICAL: Always check the logs first!**

```bash
# For dev server issues
tail -100 logs/server.log
grep -i "error\|exception\|traceback" logs/server.log | tail -50

# For test failures
tail -100 logs/test_server.log
grep -i "error\|exception\|traceback" logs/test_server.log | tail -50
```

Look for:
- Full stack trace with file:line references
- Timestamp of when error occurred
- Related HTTP requests (method, path, status)
- Database errors (asyncpg, SQL)

### Step 3: Search Codebase

Find related files based on error context:

```bash
# Search for error text
grep -r "error message text" src/

# Search for function/class names from traceback
grep -r "function_name" src/

# Find the file mentioned in traceback
# Example: src/melting/core/jobs/job_manager.py:123
```

### Step 4: Trace the Code Path

1. Start from the entry point (API route, agent tool, etc.)
2. Follow the call chain through managers → DAOs
3. Identify where the error originates
4. Check related code for context

### Step 5: Identify Root Cause

Common causes to check:
- **Missing await** on async methods
- **Wrong method name** (verify actual method exists)
- **Missing import** or incorrect import path
- **Type mismatch** (expecting dict vs object)
- **Database schema mismatch** (column doesn't exist)
- **Missing validation** (null/empty values)
- **Exception swallowing** hiding real error

### Step 6: Propose Fix

Before implementing:
1. Explain what caused the error
2. Describe the fix approach
3. Identify files that need changes
4. Consider if tests need updating

### Step 7: Verify Fix

After implementing:
1. Reproduce the original error scenario - confirm it's fixed
2. Run related tests:
   ```bash
   ./tests/run_tests.sh --test test_relevant_file
   ```
3. Check for regressions in related functionality
4. Verify no new linting errors:
   ```bash
   ruff check src/melting/path/to/changed/file.py
   ```

## Common Error Patterns

| Error Pattern | Likely Cause | Where to Look |
|---------------|--------------|---------------|
| `AttributeError: 'X' has no attribute 'Y'` | Wrong method name or missing attribute | Check class definition |
| `TypeError: object X can't be used in 'await'` | Calling sync method with await | Check if method is async |
| `RuntimeWarning: coroutine was never awaited` | Missing await on async call | Add await |
| `asyncpg.exceptions.*` | Database issue | Check DAO, schema, connection |
| `ValidationException` | Invalid input data | Check validation logic |
| `SystemOperationException` | Internal operation failed | Check wrapped exception in logs |
| `KeyError: 'X'` | Missing dict key | Check data structure, avoid dict.get fallbacks |
| `500 Internal Server Error` | Unhandled exception | Check logs/server.log for traceback |

## Architecture Reminders

When fixing bugs, remember:
- **Routes** delegate to **Managers** (no business logic in routes)
- **Managers** use **DAOs** for data access (no direct SQL in managers)
- **DAOs** inherit from `BaseDAO` and use `_execute_query` or `_execute_in_transaction`
- **No fallbacks** - fail fast with clear errors
- **No exception swallowing** - convert to `SystemOperationException` with context

## If Stuck

1. Re-read the full traceback in logs
2. Add temporary debug logging to trace execution
3. Check if similar code exists elsewhere that works
4. Verify method signatures (async vs sync, parameter types)
5. Ask for more context about when/how the error occurs
