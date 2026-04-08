---
name: local-logs
description: Use when investigating local development issues by reading log files. Covers logs/server.log (dev) and logs/test_server.log (tests). Protects context window from verbose log output.
---

# Local Log Investigation

STARTER_CHARACTER = 📋

When starting, announce: "📋 Using LOCAL-LOGS skill — Reading local log files"

## Log Files

| File | Purpose |
|------|---------|
| `logs/server.log` | Dev server logs (from `./scripts/run_dev_server.sh`) |
| `logs/test_server.log` | Test server logs (from `./tests/run_tests.sh`) |

All logging uses `app_logger` from `melting.infra.logging`.

## Context Window Protection

**CRITICAL: Do not dump raw logs into the conversation.** Log files are verbose and will bloat the context window fast.

Instead:
1. Pipe grep/tail output to a file: `grep "ERROR" logs/server.log > logs/investigation.md`
2. Save only the **relevant** lines — errors, stack traces, timestamps that matter
3. Write findings to `logs/investigation_YYYY-MM-DD.md` with a structured summary
4. Reference the file in conversation — don't paste log contents inline

```bash
# Save to file, then read only what matters
grep -B5 -A10 "ERROR" logs/server.log > logs/investigation.md

# Never do this — floods the context
cat logs/server.log
tail -n 500 logs/server.log
```

## Reading Logs

### Search for Errors

```bash
# Find all errors
grep -i "error\|exception\|traceback" logs/server.log

# Errors with surrounding context
grep -B5 -A5 "ERROR" logs/server.log

# Count errors by type
grep -oP '(?<=ERROR: )\w+' logs/server.log | sort | uniq -c | sort -rn
```

### Tail Recent Activity

```bash
# Last 100 lines
tail -n 100 logs/server.log

# Follow in real-time
tail -f logs/server.log
```

### Filter by Request/User

```bash
# Find all logs for a specific user
grep "user_id" logs/server.log
```

### Stack Trace Extraction

```bash
# Find traceback and print until next log entry
grep -A 30 "Traceback" logs/server.log | head -50
```

## Investigation Process

### Step 1: Find the Error

- Check most recent logs for errors
- Get the timestamp range of the issue
- Identify which log file is relevant (server.log vs test_server.log)

### Step 2: Get Context

- Read surrounding lines for the full picture
- Trace the request from start to failure

### Step 3: Write Investigation File

Save findings to `logs/investigation_YYYY-MM-DD.md`:

```markdown
# Log Investigation — YYYY-MM-DD

## Summary
One-line description of the issue.

## Key Errors
(paste only the relevant log lines)

## Timeline
- HH:MM — first occurrence
- HH:MM — last occurrence

## Root Cause
What went wrong and why.

## Fix
What needs to change.
```

### Step 4: Report

Summarize in conversation:
- **Error**: what went wrong
- **Location**: file:line from stack trace
- **Trigger**: what caused it
- **Frequency**: one-off or recurring
