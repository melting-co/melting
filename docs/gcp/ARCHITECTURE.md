# Melting GCP Architecture

**Last Updated:** 2026-03-16

This document covers the complete GCP deployment architecture for Melting, including the main application (Cloud Run) and the scraper microservice (GCE).

---

## High-Level Architecture

```
                                    ┌─────────────────────────────────────┐
                                    │           GitHub Actions            │
                                    │     (CI/CD via Workload Identity)   │
                                    └──────────────┬──────────────────────┘
                                                   │
                                    ┌──────────────▼──────────────────────┐
                                    │           Cloud Build               │
                                    │      (Build & Push Images)          │
                                    └──────────────┬──────────────────────┘
                                                   │
                          ┌────────────────────────┴────────────────────────┐
                          │                                                 │
                          ▼                                                 ▼
         ┌────────────────────────────────┐          ┌────────────────────────────────┐
         │      Artifact Registry          │          │      Artifact Registry          │
         │  gcr.io/.../melting            │          │  gcr.io/.../scraper-service    │
         └───────────────┬────────────────┘          └───────────────┬────────────────┘
                         │                                            │
                         ▼                                            ▼
┌─────────────────────────────────────────┐    ┌─────────────────────────────────────────┐
│            CLOUD RUN                     │    │              GCE VM                      │
│            (melting)                     │    │         (scraper-service)                │
│                                          │    │                                          │
│  ┌────────────────────────────────────┐  │    │  ┌────────────────────────────────────┐  │
│  │  FastAPI Backend                    │  │    │  │  FastAPI Scraper Service           │  │
│  │  - API Routes                       │  │    │  │  - /health, /health/detailed       │  │
│  │  - Business Logic (Managers)        │  │    │  │  - /queue/career                   │  │
│  │  - Data Access (DAOs)               │  │    │  │  - /queue/job-detail               │  │
│  │  - APScheduler (Background Jobs)    │  │    │  │  - /scrape/job                     │  │
│  │  - LLM Integration                  │  │    │  │                                    │  │
│  └────────────────────────────────────┘  │    │  │  Patchright + browserforge + Xvfb  │  │
│                                          │    │  │  (stealth Chrome - no gVisor)      │  │
│  ┌────────────────────────────────────┐  │    │  └────────────────────────────────────┘  │
│  │  React Frontend (Static)            │  │    │                                          │
│  └────────────────────────────────────┘  │    │  Internal IP: 10.128.0.2                 │
│                                          │    │  Port: 8080                              │
│  2 vCPU, 8GB RAM                         │    │  e2-medium (2 vCPU, 4GB RAM)             │
│  Min: 0, Max: 3 instances                │    │  SPOT provisioning (preemptible)         │
│                                          │    │                                          │
│  HTTP calls to scraper ──────────────────┼────┼──▶ (Internal VPC only)                   │
│                                          │    │                                          │
└────────────────┬────────────────────────┘    └──────────────────────────────────────────┘
                 │
    ┌────────────┼────────────┬────────────────┐
    │            │            │                │
    ▼            ▼            ▼                ▼
┌────────┐  ┌────────┐  ┌──────────┐  ┌─────────────┐
│Cloud   │  │Secret  │  │   GCS    │  │  External   │
│SQL     │  │Manager │  │ Bucket   │  │   APIs      │
│        │  │        │  │          │  │             │
│Postgres│  │18+     │  │melting-  │  │- OpenAI     │
│melting │  │secrets │  │io-user-  │  │- Apollo     │
│_db     │  │        │  │data      │  │- Gmail      │
└────────┘  └────────┘  └──────────┘  └─────────────┘
```

---

## Services Overview

| Service | Type | Purpose | URL/IP |
|---------|------|---------|--------|
| **melting** | Cloud Run | Main application (API + Frontend) | `https://melting.live` |
| **scraper-service** | GCE VM | Browser automation for web scraping | `10.128.0.2:8080` (internal) |
| **melting-db** | Cloud SQL | PostgreSQL database | Via Cloud SQL Proxy |

---

## 1. Main Application (Cloud Run)

### Overview
The main Melting application runs on Cloud Run, serving both the FastAPI backend and React frontend.

### Configuration

| Setting | Value |
|---------|-------|
| **Region** | us-central1 |
| **Memory** | 8 GB |
| **CPU** | 2 |
| **Min Instances** | 0 (scales to zero when idle) |
| **Max Instances** | 3 |
| **Concurrency** | 80 requests/instance |
| **Timeout** | 300s |
| **Port** | 8080 |

### Deployment

**Automatic (via GitHub Actions):**
1. Push to `main` branch
2. GitHub Actions runs lint + tests
3. On success, triggers Cloud Build
4. Cloud Build builds image → pushes to Artifact Registry → deploys to Cloud Run

**Manual:**
```bash
gcloud builds submit --config=cloudbuild.yaml --project=melting-479219
```

### Files
- `Dockerfile` - Multi-stage build (Node.js + Python + Playwright)
- `cloudbuild.yaml` - Cloud Build configuration
- `.github/workflows/ci.yml` - GitHub Actions workflow

### Why Playwright Doesn't Work Here
Cloud Run uses gVisor sandbox which blocks:
- D-Bus socket (`/run/dbus/system_bus_socket`)
- inotify (`/proc/sys/fs/inotify/max_user_watches`)
- NETLINK sockets

Result: Browser launches but hangs for 120 seconds, then times out.

**Solution:** Offload browser automation to the scraper microservice on GCE.

---

## 2. Scraper Microservice (GCE VM)

### Overview
A dedicated FastAPI service running Playwright/Chromium natively on a GCE VM. Cloud Run calls this service via HTTP over the internal VPC network.

### Configuration

| Setting | Value |
|---------|-------|
| **VM Name** | scraper-service |
| **Zone** | us-central1-a |
| **Machine Type** | e2-medium (2 vCPU, 4GB RAM) |
| **Provisioning** | SPOT (preemptible, ~60% cheaper) |
| **Internal IP** | 10.128.0.2 |
| **Port** | 8080 |
| **OS** | Debian 12 + Docker |
| **Container** | `gcr.io/melting-479219/scraper-service` |

**Note on SPOT:** SPOT VMs can be preempted by GCP with 30s notice when capacity is needed. Since the scraper runs on-demand, this is acceptable. If preempted, restart manually:
```bash
gcloud compute instances start scraper-service --zone=us-central1-a
```

### Endpoints

| Endpoint | Auth | Description |
|----------|------|-------------|
| `GET /health` | No | Basic health check |
| `GET /health/browser` | No | Deep check - verifies Playwright works |
| `POST /test-browser` | Yes | Test browser launch + navigation |
| `POST /scrape/career` | Yes | Scrape single company career page |
| `POST /scrape/career/batch` | Yes | Batch scrape multiple companies |
| `POST /scrape/gallery` | Yes | Scrape startups.gallery |
| `POST /scrape/website` | Yes | Generic website scraping |

### Authentication
All protected endpoints require:
```
Authorization: Bearer <SCRAPER_AUTH_TOKEN>
```

Default token: `dev-token` (set via environment variable)

### Deployment

```bash
cd services/scraper
./deploy.sh
```

This script:
1. Builds image via Cloud Build
2. SSHs to VM and pulls latest image
3. Restarts container with environment variables

### Files
```
services/scraper/
├── main.py              # FastAPI app
├── requirements.txt     # Dependencies
├── Dockerfile           # Python + Playwright + Chromium
├── deploy.sh            # One-command deploy
├── setup-gce.sh         # One-time VM setup
├── cloudbuild.yaml      # Cloud Build config
├── core/
│   ├── config.py        # Environment config
│   ├── logging.py       # Simple logger
│   └── exceptions.py    # ScraperException
└── scrapers/            # Scraper implementations
```

### Secrets

In production, secrets are loaded directly from GCP Secret Manager at startup (see `core/config.py`):

| Secret | Description |
|--------|-------------|
| `SCRAPER_AUTH_TOKEN` | Token for authenticating requests |
| `OPENAI_API_KEY` | For LLM-based job extraction |
| `SCRAPER_WEBHOOK_SECRET` | For authenticating webhook callbacks |

The VM's service account has `roles/secretmanager.secretAccessor` to access these secrets.

In development, these can be set via environment variables or `.env` file.

### Network Security
- **No public IP** - Only accessible from within VPC
- **Firewall rule** - `allow-scraper-internal`: port 8080, source 10.0.0.0/8
- **Token auth** - All requests must include bearer token

---

## 3. Communication Between Services

### Cloud Run → Scraper Service

Cloud Run calls the scraper service via HTTP over the internal VPC:

```python
# src/melting/connectors/scraper_client.py
result = await scraper_client.queue_career_scrape(
    company_id="uuid",
    domain="stripe.com",
    company_name="Stripe",
    career_page_url="https://stripe.com/jobs"  # optional
)
# Returns immediately: {"job_id": "...", "status": "queued"}
# Results delivered async via HMAC-signed webhook
```

### Request Flow (Async via Webhooks)

```
Cloud Run (melting)
  │
  ├── POST /queue/career (internal VPC)
  ▼
GCE VM (scraper-service)
  │
  ├── Worker processes job
  ├── Path 1-3: ATS API (fast, no browser)
  ├── Path 4: Patchright browser + LLM extraction
  │
  ├── POST /api/internal/scraper/jobs (HMAC-signed webhook)
  ▼
Cloud Run (melting)
  │
  ├── Receives webhook, updates database
  ├── Publishes SSE event
  ▼
Frontend refreshes with new jobs
```

---

## 4. Database (Cloud SQL)

### Configuration

| Setting | Value |
|---------|-------|
| **Instance** | melting-db |
| **Type** | PostgreSQL 15 |
| **Tier** | db-f1-micro (shared) |
| **Region** | us-central1 |
| **Database** | melting_db |
| **User** | postgres |

### Connecting

**From Cloud Run:**
Via Cloud SQL Proxy (automatic with `--set-cloudsql-instances`)

**From local:**
```bash
# Start proxy
cloud-sql-proxy melting-479219:us-central1:melting-db --port=5433

# Connect
PGPASSWORD="$DB_PASSWORD" psql -h localhost -p 5433 -U postgres -d melting_db
```

### Running Migrations
```bash
# With proxy running
PGPASSWORD="$DB_PASSWORD" psql -h localhost -p 5433 -U postgres -d melting_db \
  -f scripts/create_database.sql
```

---

## 5. Secret Manager

All sensitive configuration is stored in GCP Secret Manager:

| Secret | Description |
|--------|-------------|
| `DB_HOST` | Cloud SQL connection string |
| `DB_PASSWORD` | Database password |
| `JWT_SECRET_KEY` | JWT signing key |
| `OPENAI_API_KEY` | OpenAI API key |
| `APOLLO_API_KEY` | Apollo.io API key |
| `GMAIL_CLIENT_*` | Gmail OAuth credentials |
| `SCRAPER_AUTH_TOKEN` | Scraper service auth token |
| ... | (see full list in gcp-deployment-setup.md) |

### Accessing Secrets

**In Cloud Run:** Mounted automatically via `--set-secrets` in cloudbuild.yaml

**Manually:**
```bash
gcloud secrets versions access latest --secret=SECRET_NAME
```

---

## 6. Storage (GCS)

### Bucket
- **Name:** `melting-io-user-data`
- **Purpose:** User file storage (resumes, documents)
- **Access:** Via `gcs_client.py` connector

---

## 7. Cost Estimate

| Service | Configuration | Est. Monthly Cost |
|---------|--------------|-------------------|
| Cloud Run | 0-3 instances, 8GB RAM, scales to zero | ~$15-25 |
| Cloud SQL | db-f1-micro (25 connections) | ~$9 |
| GCE VM | e2-medium, SPOT provisioning | ~$5 |
| VPC Connector | 2-10 e2-micro instances | ~$7-10 |
| Artifact Registry | ~10 images (cleanup policy) | ~$2 |
| Secret Manager | 18+ secrets | <$1 |
| Cloud Build | E2_MEDIUM machine | ~$2-5/build |
| **Total** | | **~$45-55/month** |

**Cost optimizations applied (March 2026):**
- Cloud Run min-instances=0 (scale to zero when idle)
- Cloud Run max-instances=3 (sufficient for ~100 users)
- Scraper VM converted to SPOT provisioning (~60% savings)
- Artifact Registry cleanup policy (keeps 10 newest images)

---

## 8. Monitoring & Logs

### Cloud Run Logs
```bash
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=melting" \
  --project=melting-479219 --limit=50
```

### Scraper Service Logs
```bash
gcloud compute ssh scraper-service --zone=us-central1-a --command="docker logs scraper --tail 50"
```

### Cloud Build Logs
https://console.cloud.google.com/cloud-build/builds?project=melting-479219

---

## 9. Useful Commands

### Cloud Run
```bash
# Check service status
gcloud run services describe melting --region=us-central1

# View logs
gcloud run services logs read melting --region=us-central1 --limit=20

# Manual deploy
gcloud builds submit --config=cloudbuild.yaml
```

### Scraper Service
```bash
# SSH to VM
gcloud compute ssh scraper-service --zone=us-central1-a

# View container logs
gcloud compute ssh scraper-service --zone=us-central1-a --command="docker logs scraper"

# Restart container
gcloud compute ssh scraper-service --zone=us-central1-a --command="docker restart scraper"

# Deploy update
cd services/scraper && ./deploy.sh

# Test health
gcloud compute ssh scraper-service --zone=us-central1-a --command="curl localhost:8080/health"
```

### Database
```bash
# Start proxy
cloud-sql-proxy melting-479219:us-central1:melting-db --port=5433

# Connect
PGPASSWORD="$DB_PASSWORD" psql -h localhost -p 5433 -U postgres -d melting_db
```

### Secrets
```bash
# List secrets
gcloud secrets list

# View secret
gcloud secrets versions access latest --secret=SECRET_NAME

# Update secret
echo -n "new_value" | gcloud secrets versions add SECRET_NAME --data-file=-
```

---

## 10. Firewall Rules

| Rule | Direction | Port | Source | Target |
|------|-----------|------|--------|--------|
| `allow-scraper-internal` | Ingress | 8080 | 10.0.0.0/8 | scraper-service |

---

## Related Documentation

- `docs/gcp-deployment-setup.md` - Original Cloud Run setup details
- `plans/scraping_service/PLAN.md` - Scraper service implementation plan
- `plans/scraping_service/STATUS.md` - Current implementation status
