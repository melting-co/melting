---
name: gcp-debugging
description: Debug production issues on GCP. Use when investigating Cloud Run or Cloud SQL issues.
---

# GCP Production Debugging

STARTER_CHARACTER = ☁️

## Infrastructure Overview

| Service | GCP Product | Purpose |
|---------|-------------|---------|
| Backend API | Cloud Run | FastAPI application |
| Database | Cloud SQL (PostgreSQL) | Main database |
| Scraper | GCE VM | Job discovery service |
| Storage | GCS | User files, content |
| Secrets | Secret Manager | API keys, credentials |

## Cloud Run Logs

### View Recent Logs

```bash
# Last 100 log entries
gcloud run services logs read melting --limit=100 --region=us-central1

# Tail logs in real-time
gcloud run services logs tail melting --region=us-central1

# Filter by severity
gcloud run services logs read melting --limit=50 --region=us-central1 \
  --log-filter="severity>=ERROR"
```

### Search for Specific Errors

```bash
# Search for specific text
gcloud logging read 'resource.type="cloud_run_revision" AND textPayload:~"error"' \
  --limit=50 --format="table(timestamp,textPayload)"

# Search by time range
gcloud logging read 'resource.type="cloud_run_revision"' \
  --freshness=1h --limit=100
```

## Cloud SQL Debugging

### Connect to Production Database

```bash
# Via Cloud SQL Proxy (recommended)
cloud-sql-proxy melting-project:us-central1:melting-db &
psql -h 127.0.0.1 -U melting -d melting_db

# Or via gcloud
gcloud sql connect melting-db --user=melting --database=melting_db
```

### Check Database Status

```bash
# Instance status
gcloud sql instances describe melting-db --format="table(state,settings.tier)"

# Active connections
gcloud sql operations list --instance=melting-db --limit=10
```

### Common Queries

```sql
-- Check recent errors in logs table (if exists)
SELECT * FROM system_logs WHERE level = 'ERROR' ORDER BY created_at DESC LIMIT 20;

-- Check active connections
SELECT * FROM pg_stat_activity WHERE datname = 'melting_db';

-- Table sizes
SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
FROM pg_catalog.pg_statio_user_tables ORDER BY pg_total_relation_size(relid) DESC;
```

## Cloud Run Service Info

```bash
# Service details
gcloud run services describe melting --region=us-central1

# List revisions
gcloud run revisions list --service=melting --region=us-central1

# Check current traffic split
gcloud run services describe melting --region=us-central1 \
  --format="table(status.traffic.percent,status.traffic.revisionName)"
```

## Common Issues

### 1. Connection Timeout

```
Error: Connection to Cloud SQL failed
```

- Check VPC connector status
- Verify Cloud SQL instance is running
- Check connection limits

```bash
gcloud compute networks vpc-access connectors describe melting-vpc-connector \
  --region=us-central1
```

### 2. Memory/CPU Issues

```bash
# Check resource usage
gcloud run services describe melting --region=us-central1 \
  --format="yaml(spec.template.spec.containers[0].resources)"

# Update resources if needed
gcloud run services update melting --memory=1Gi --cpu=2 --region=us-central1
```

### 3. Cold Start Issues

```bash
# Set minimum instances
gcloud run services update melting --min-instances=1 --region=us-central1
```

### 4. Secret Access Issues

```bash
# List secrets
gcloud secrets list

# Check secret permissions
gcloud secrets get-iam-policy JWT_SECRET

# View secret value (careful!)
gcloud secrets versions access latest --secret=JWT_SECRET
```

## Scraper VM (GCE)

```bash
# SSH into scraper VM
gcloud compute ssh scraper-vm --zone=us-central1-a

# View scraper logs
sudo journalctl -u scraper -f

# Check scraper status
sudo systemctl status scraper
```

## Quick Diagnostics

```bash
# Full service health check
gcloud run services describe melting --region=us-central1 \
  --format="table(status.conditions.type,status.conditions.status,status.conditions.message)"

# Recent deployments
gcloud run revisions list --service=melting --region=us-central1 --limit=5

# Error rate (last hour)
gcloud logging read 'resource.type="cloud_run_revision" AND severity>=ERROR' \
  --freshness=1h --format="value(timestamp)" | wc -l
```
