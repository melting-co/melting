---
name: prod-logs
description: Use when investigating production issues via GCP Cloud Logging. Covers Cloud Run (backend API), Cloud SQL (database), and GCE (scraper VM) log querying and error triage.
---

# Production Log Investigation

STARTER_CHARACTER = ☁️

When starting, announce: "☁️ Using PROD-LOGS skill — Investigating production logs"

## Pre-check

1. Read `@.claude/references/gcp-infrastructure.md` for GCP service names, gcloud commands, and common issues
2. Confirm correct project: `gcloud config get-value project` (expect `melting-479219`)

## Context Window Protection

**CRITICAL: Do not dump raw logs into the conversation.** Pipe to a file first, then read only what matters.

```bash
gcloud run services logs read melting --limit=200 --region=us-central1 \
  --log-filter="severity>=ERROR" > logs/investigation.md
```

## Process

### Step 1: Scope the Problem
- When did it start? (check recent deployments)
- What's the error? (read error logs)
- How frequent? (error count)
- Which service? (Cloud Run backend, GCE scraper, Cloud SQL)

### Step 2: Read the Logs
- Start with errors in the last hour
- Look for patterns — is it one endpoint, one user, or everything?
- Correlate with recent deploys

### Step 3: Identify Root Cause
- Application error → read stack trace, find the code
- Infrastructure → check resource limits, connections, VPC
- Database → check connections, slow queries, locks
- Scraper → SSH in, check Docker logs

### Step 4: Report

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

Summarize in conversation — don't paste raw logs.
