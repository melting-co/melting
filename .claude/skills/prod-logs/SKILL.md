---
name: prod-logs
description: Use when investigating production issues via GCP Cloud Logging. Covers Cloud Run (backend API), Cloud SQL (database), and GCE (scraper VM) log querying and error triage.
---

# Production Log Investigation (GCP)

STARTER_CHARACTER = ☁️

When starting, announce: "☁️ Using PROD-LOGS skill — Investigating production logs"

## Melting GCP Infrastructure

| Service | Type | Name | Region |
|---------|------|------|--------|
| Backend API | Cloud Run | `melting` | `us-central1` |
| Database | Cloud SQL | `melting-479219:us-central1:melting-db` | `us-central1` |
| Scraper | GCE VM | `scraper-service` | `us-central1-a` |
| VPC Connector | | `melting-vpc-connector` | `us-central1` |

- **GCP Project:** `melting-479219`
- **Prod database:** `melting_db_v2` (user: `melting`)
- **Prod URL:** `api.melting.live` (backend), `melting.live` (frontend on Vercel)
- **Scraper internal IP:** `10.128.0.2:8080`

## Pre-check

```bash
# Confirm correct project
gcloud config get-value project
# Should output: melting-479219
```

## Context Window Protection

**CRITICAL: Do not dump raw logs into the conversation.** Pipe to a file first.

```bash
# Save to file, then read only what matters
gcloud run services logs read melting --limit=200 --region=us-central1 \
  --log-filter="severity>=ERROR" > logs/investigation.md

# Never do this — floods the context
gcloud run services logs read melting --limit=200 --region=us-central1
```

## Quick Diagnostics

```bash
# Service health
gcloud run services describe melting --region=us-central1 \
  --format="table(status.conditions.type,status.conditions.status,status.conditions.message)"

# Error count last hour
gcloud logging read 'resource.type="cloud_run_revision" AND severity>=ERROR' \
  --freshness=1h --format="value(timestamp)" | wc -l

# Recent deployments
gcloud run revisions list --service=melting --region=us-central1 --limit=5
```

## Cloud Run Logs (Backend API)

### View Recent Logs

```bash
# Last 100 entries
gcloud run services logs read melting --limit=100 --region=us-central1

# Tail in real-time
gcloud run services logs tail melting --region=us-central1

# Errors only
gcloud run services logs read melting --limit=50 --region=us-central1 \
  --log-filter="severity>=ERROR"
```

### Search for Specific Errors

```bash
# Search by text
gcloud logging read 'resource.type="cloud_run_revision" AND textPayload:~"error message"' \
  --limit=50 --format="table(timestamp,textPayload)"

# Search by time range
gcloud logging read 'resource.type="cloud_run_revision"' \
  --freshness=1h --limit=100

# Search structured logs (JSON payload)
gcloud logging read 'resource.type="cloud_run_revision" AND jsonPayload.level="ERROR"' \
  --limit=50 --format="json(timestamp,jsonPayload)"

# Filter by specific revision
gcloud logging read 'resource.type="cloud_run_revision" AND resource.labels.revision_name="melting-00042-abc"' \
  --limit=50
```

## Cloud SQL Debugging

```bash
# Connect via proxy
cloud-sql-proxy melting-479219:us-central1:melting-db &
psql -h 127.0.0.1 -p 5433 -U melting -d melting_db_v2

# Instance status
gcloud sql instances describe melting-db --format="table(state,settings.tier)"

# Check active connections (run in psql)
SELECT count(*) FROM pg_stat_activity WHERE datname = 'melting_db_v2';

# Slow queries (if pg_stat_statements enabled)
SELECT query, calls, mean_exec_time, total_exec_time
FROM pg_stat_statements ORDER BY mean_exec_time DESC LIMIT 10;
```

## GCE VM Logs (Scraper)

```bash
# SSH into scraper VM
gcloud compute ssh scraper-service --zone=us-central1-a

# View Docker container logs
docker logs scraper-service --tail=100
docker logs scraper-service --since=1h

# Check container status
docker ps -a | grep scraper
```

## Common Issues

### Connection Timeout (Backend → DB or Scraper)
```bash
# Check VPC connector
gcloud compute networks vpc-access connectors describe melting-vpc-connector \
  --region=us-central1

# Check Cloud SQL instance state
gcloud sql instances describe melting-db --format="value(state)"

# Check scraper VM is running
gcloud compute instances describe scraper-service --zone=us-central1-a \
  --format="value(status)"
```

### Memory/CPU Issues
```bash
# Check Cloud Run resource limits
gcloud run services describe melting --region=us-central1 \
  --format="yaml(spec.template.spec.containers[0].resources)"
# Expected: 1Gi memory, 1 CPU
```

### Cold Start Problems
```bash
# Check min instances (expected: 0)
gcloud run services describe melting --region=us-central1 \
  --format="value(spec.template.metadata.annotations.'autoscaling.knative.dev/minScale')"
```

### Secret Access Issues
```bash
gcloud secrets list --project=melting-479219
gcloud secrets get-iam-policy SECRET_NAME
```

## Investigation Process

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
