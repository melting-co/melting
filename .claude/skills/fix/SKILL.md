---
name: fix
description: Debug and fix a specific bug or error. Use when investigating errors, test failures, or unexpected behavior.
---

# Fix Bug or Error

STARTER_CHARACTER = 🔧

**Usage:** `/fix <error message or bug description>`

## Pre-check

Read the **Anti-Patterns** section of `agent_docs/code-quality.md` — common root causes live there.

## Process

### Step 1: Parse the Error

- What type of error? (Python exception, HTTP error, validation error)
- What component is affected? (API, database, MCP, frontend)
- Is there a file path or line number mentioned?

### Step 2: Check Server Logs

**CRITICAL: Always check logs first!**

```bash
tail -100 logs/server.log       # dev server issues
tail -100 logs/test_server.log  # test failures
```

### Step 3: Search Codebase

Use Grep/Glob to find related files based on error context — error text, function names from traceback, file paths.

### Step 4: Trace the Code Path

1. Start from the entry point (API route, MCP tool, etc.)
2. Follow the call chain: Routes → Managers → DAOs
3. Identify where the error originates

### Step 5: Identify Root Cause

Investigate — don't guess. Read the actual code path end to end.

### Step 6: Propose Fix

Before implementing:
1. Explain what caused the error
2. Describe the fix approach
3. Identify files that need changes
4. Consider if tests need updating

### Step 7: Verify Fix

1. Reproduce the original error — confirm it's fixed
2. Run related tests: `./tests/run_tests.sh --test test_relevant_file`
3. Check for regressions in related functionality

### Step 8: Log Debug Session

If an active spec exists (`${SPEC_DIR}`), write a session log to `${SPEC_DIR}/qa_debug_sessions/NNN_description.md` capturing what was investigated, root cause, fix applied, and verification results.
