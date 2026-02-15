---
name: fix
description: Debug and fix a specific bug or error. Use when investigating errors, test failures, or unexpected behavior.
---

# Fix Bug or Error

STARTER_CHARACTER = 🔧

**Usage:** `/fix <error message or bug description>`

## Debugging Workflow

### Step 1: Parse the Error

Analyze the error message or bug description:
- What type of error? (Python exception, HTTP error, validation error)
- What component is affected? (API, database, MCP, frontend)
- Is there a file path or line number mentioned?

### Step 2: Check Server Logs

**CRITICAL: Always check logs first!**

```bash
# For dev server issues
tail -100 logs/server.log

# For test failures
tail -100 logs/test_server.log

# Search for errors
grep -i "error\|exception\|traceback" logs/server.log | tail -50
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
```

### Step 4: Trace the Code Path

1. Start from the entry point (API route, MCP tool, etc.)
2. Follow the call chain: Routes → Managers → DAOs
3. Identify where the error originates
4. Check related code for context

### Step 5: Identify Root Cause

Common causes:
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
1. Reproduce the original error - confirm it's fixed
2. Run related tests:
   ```bash
   ./tests/run_tests.sh --test test_relevant_file
   ```
3. Check for regressions in related functionality
4. Verify no new linting errors

## Common Error Patterns

| Error Pattern | Likely Cause | Where to Look |
|---------------|--------------|---------------|
| `AttributeError: 'X' has no attribute 'Y'` | Wrong method name | Check class definition |
| `TypeError: can't be used in 'await'` | Calling sync with await | Check if method is async |
| `coroutine was never awaited` | Missing await | Add await |
| `asyncpg.exceptions.*` | Database issue | Check DAO, schema |
| `ValidationException` | Invalid input | Check validation logic |
| `SystemOperationException` | Internal failure | Check logs for wrapped exception |
| `KeyError: 'X'` | Missing dict key | Check data structure |
| `500 Internal Server Error` | Unhandled exception | Check logs/server.log |

## Architecture Reminders

When fixing bugs, remember:
- **Routes** delegate to **Managers** (no business logic in routes)
- **Managers** use **DAOs** (no direct SQL in managers)
- **DAOs** inherit from `BaseDAO`
- **No fallbacks** - fail fast with clear errors
- **No exception swallowing** - convert to `SystemOperationException`
