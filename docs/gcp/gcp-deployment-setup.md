# Melting GCP Deployment Documentation

This document covers the complete GCP deployment setup for Melting, completed on December 17, 2025.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         GitHub Repository                            │
│                              │                                       │
│                              ▼                                       │
│                   ┌──────────────────┐                              │
│                   │  GitHub Actions  │                              │
│                   │                  │                              │
│                   │  PR: Lint + Test │                              │
│                   │  Main: + Deploy  │                              │
│                   └────────┬─────────┘                              │
│                            │                                         │
│            Workload Identity Federation (keyless)                    │
│                            │                                         │
│                            ▼                                         │
│                   ┌──────────────────┐                              │
│                   │   Cloud Build    │                              │
│                   │  (Build & Push)  │                              │
│                   └────────┬─────────┘                              │
│                            │                                         │
│                            ▼                                         │
│                  ┌─────────────────┐                                │
│                  │    Artifact     │                                │
│                  │    Registry     │                                │
│                  └────────┬────────┘                                │
│                           │                                          │
│                           ▼                                          │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                       Cloud Run                               │   │
│  │  ┌──────────────────────────────────────────────────────┐    │   │
│  │  │  Melting Container                                     │    │   │
│  │  │  - FastAPI backend (port 8080)                        │    │   │
│  │  │  - React frontend (static files)                      │    │   │
│  │  │  - APScheduler (background jobs)                      │    │   │
│  │  │  - LLM Integration (OpenAI/Anthropic)                 │    │   │
│  │  └──────────────────────────────────────────────────────┘    │   │
│  │                                                               │   │
│  │  Config: min-instances=0, max-instances=3                     │   │
│  │  Memory: 8GB, CPU: 2                                          │   │
│  └───────────────────────────┬───────────────────────────────────┘   │
│                              │                                       │
│               ┌──────────────┼──────────────┐                        │
│               │              │              │                        │
│               ▼              ▼              ▼                        │
│       ┌─────────────┐ ┌─────────────┐ ┌─────────────┐               │
│       │  Cloud SQL  │ │   Secret    │ │    GCS      │               │
│       │ (PostgreSQL)│ │   Manager   │ │  (Storage)  │               │
│       │ melting-db  │ │  (secrets)  │ │ melting-io- │               │
│       │             │ │             │ │ user-data   │               │
│       └─────────────┘ └─────────────┘ └─────────────┘               │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

## GCP Resources Created

| Resource | Name | Details |
|----------|------|---------|
| **Cloud SQL** | `melting-db` | PostgreSQL 15, db-f1-micro, us-central1 |
| **Cloud Run** | `melting` | 8GB RAM, 2 vCPU, min 0 / max 3 instances |
| **GCE VM** | `scraper-service` | e2-medium, SPOT provisioning, us-central1-a |
| **Artifact Registry** | `melting` | Docker images (cleanup keeps 10 newest) |
| **VPC Connector** | `melting-vpc-connector` | For Cloud Run → Cloud SQL connection |
| **GCS Bucket** | `melting-io-user-data` | User file storage (pre-existing) |
| **Secret Manager** | 18+ secrets | All sensitive configuration |

## Secret Manager Secrets

All sensitive values are stored in GCP Secret Manager:

| Secret Name | Description |
|-------------|-------------|
| `DB_HOST` | `/cloudsql/melting-479219:us-central1:melting-db` |
| `DB_PORT` | `5432` |
| `DB_NAME` | `melting_db` |
| `DB_USER` | `postgres` |
| `DB_PASSWORD` | Auto-generated secure password |
| `JWT_SECRET_KEY` | JWT signing key |
| `MELTING_MASTER_KEY` | Field encryption key |
| `TOKEN_ENCRYPTION_KEY` | OAuth token encryption (Fernet) |
| `OPENAI_API_KEY` | OpenAI API key |
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `APOLLO_API_KEY` | Apollo.io API key |
| `GMAIL_CLIENT_ID` | Gmail OAuth client ID |
| `GMAIL_CLIENT_SECRET` | Gmail OAuth client secret |
| `SYSTEM_GMAIL_EMAIL` | System email for transactional emails |
| `SYSTEM_GMAIL_REFRESH_TOKEN_ENCRYPTED` | Encrypted Gmail refresh token |
| `GCP_PROJECT_ID` | `melting-479219` |
| `GCS_BUCKET_NAME` | `melting-io-user-data` |
| `ADMIN_PASSWORD_HASH` | Admin password bcrypt hash |
| `APOLLO_MONTHLY_CREDITS` | Monthly Apollo credit limit |
| `APOLLO_PER_USER_CREDITS` | Per-user Apollo credit quota |
| `LLM_PROVIDER` | LLM provider (`openai` or `anthropic`) |
| `LLM_MODEL` | LLM model name (e.g., `gpt-4o`) |
| `LLM_DAILY_TOKENS` | Daily token limit for LLM |
| `LLM_PER_USER_DAILY_TOKENS` | Per-user daily token quota |
| `ENVIRONMENT` | Environment name (`production`) |

## CI/CD Pipeline

### GitHub Actions (CI + CD)
- **File**: `.github/workflows/ci.yml`
- **Triggers**:
  - Pull requests to `main`: Runs lint + test jobs
  - Push to `main`: Runs lint + test + deploy jobs
- **Jobs**:
  1. `lint` - Ruff, Bandit, Semgrep, Mypy, custom linters
  2. `test` - pytest with PostgreSQL service container
  3. `deploy` - Authenticates to GCP via Workload Identity Federation, submits Cloud Build

### Cloud Build (Build & Deploy)
- **Triggered by**: GitHub Actions `deploy` job (via `gcloud builds submit`)
- **Steps**:
  1. Build Docker image
  2. Push to Artifact Registry
  3. Deploy to Cloud Run
- **File**: `cloudbuild.yaml`

## Workload Identity Federation (Keyless Auth)

GitHub Actions authenticates to GCP without storing service account keys using Workload Identity Federation.

### GCP Resources

| Resource | Name/ID |
|----------|---------|
| **Workload Identity Pool** | `github-pool` |
| **Workload Identity Provider** | `github-provider` |
| **Service Account** | `github-actions@melting-479219.iam.gserviceaccount.com` |
| **Project Number** | `905339220902` |

### Full Provider Path
```
projects/905339220902/locations/global/workloadIdentityPools/github-pool/providers/github-provider
```

### Service Account Roles
The `github-actions` service account has:
- `roles/cloudbuild.builds.editor` - Submit builds
- `roles/run.admin` - Deploy to Cloud Run
- `roles/iam.serviceAccountUser` - Act as service account
- `roles/storage.admin` - Cloud Build storage access
- `roles/artifactregistry.writer` - Push Docker images
- `roles/secretmanager.secretAccessor` - Access secrets

### GitHub Secrets Required

| Secret | Value |
|--------|-------|
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | `projects/905339220902/locations/global/workloadIdentityPools/github-pool/providers/github-provider` |
| `GCP_SERVICE_ACCOUNT` | `github-actions@melting-479219.iam.gserviceaccount.com` |

### Recreating Workload Identity Federation

If you need to recreate this setup:

```bash
# 1. Enable required APIs
gcloud services enable iamcredentials.googleapis.com iam.googleapis.com --project=melting-479219

# 2. Create Workload Identity Pool
gcloud iam workload-identity-pools create "github-pool" \
  --project="melting-479219" \
  --location="global" \
  --display-name="GitHub Actions Pool"

# 3. Create Provider for GitHub
gcloud iam workload-identity-pools providers create-oidc "github-provider" \
  --project="melting-479219" \
  --location="global" \
  --workload-identity-pool="github-pool" \
  --display-name="GitHub Provider" \
  --attribute-mapping="google.subject=assertion.sub,attribute.actor=assertion.actor,attribute.repository=assertion.repository,attribute.repository_owner=assertion.repository_owner" \
  --attribute-condition="assertion.repository_owner == 'melting-co'" \
  --issuer-uri="https://token.actions.githubusercontent.com"

# 4. Create Service Account
gcloud iam service-accounts create "github-actions" \
  --project="melting-479219" \
  --display-name="GitHub Actions Deploy"

# 5. Grant roles to service account
for role in cloudbuild.builds.editor run.admin iam.serviceAccountUser storage.admin artifactregistry.writer secretmanager.secretAccessor; do
  gcloud projects add-iam-policy-binding melting-479219 \
    --member="serviceAccount:github-actions@melting-479219.iam.gserviceaccount.com" \
    --role="roles/$role" \
    --condition=None
done

# 6. Allow GitHub to impersonate the service account
gcloud iam service-accounts add-iam-policy-binding "github-actions@melting-479219.iam.gserviceaccount.com" \
  --project="melting-479219" \
  --role="roles/iam.workloadIdentityUser" \
  --member="principalSet://iam.googleapis.com/projects/905339220902/locations/global/workloadIdentityPools/github-pool/attribute.repository/melting-co/melting"

# 7. Get the provider path for GitHub secrets
gcloud iam workload-identity-pools providers describe github-provider \
  --project="melting-479219" \
  --location="global" \
  --workload-identity-pool="github-pool" \
  --format="value(name)"
```

## Files Created/Modified

| File | Purpose |
|------|---------|
| `Dockerfile` | Multi-stage build (Node.js frontend + Python backend) |
| `.dockerignore` | Excludes dev files from Docker image |
| `cloudbuild.yaml` | Cloud Build pipeline configuration |
| `scripts/gcp-setup.sh` | One-time infrastructure provisioning |
| `scripts/migrate-data-to-prod.sh` | Data migration from local to Cloud SQL |
| `.github/workflows/ci.yml` | Updated to only run on PRs |

## Deployment Flow

### Automatic Deployment (Normal Flow)
1. Create PR → GitHub Actions runs lint + tests
2. Merge PR to `main` → GitHub Actions runs lint + tests + deploy
3. Deploy job authenticates to GCP via Workload Identity Federation
4. Deploy job submits Cloud Build (`gcloud builds submit`)
5. Cloud Build builds image → pushes to Artifact Registry → deploys to Cloud Run
6. Takes ~5-10 minutes total

### Manual Deployment
```bash
# Authenticate first (if not already)
gcloud auth login

# Trigger Cloud Build manually
gcloud builds submit --config=cloudbuild.yaml --project=melting-479219
```

## Database Management

### Connection Details
- **Instance**: `melting-479219:us-central1:melting-db`
- **Database**: `melting_db`
- **User**: `postgres`

### Connecting via Cloud SQL Proxy
```bash
# Start proxy (keep running in terminal)
cloud-sql-proxy melting-479219:us-central1:melting-db --port=5433

# Connect in another terminal
PGPASSWORD="YOUR_DB_PASSWORD" psql -h localhost -p 5433 -U postgres -d melting_db
```

### Running Migrations
```bash
# Start Cloud SQL Proxy first, then:
PGPASSWORD="YOUR_DB_PASSWORD" psql -h localhost -p 5433 -U postgres -d melting_db -f scripts/create_database.sql
```

### Data Migration (One-Time)
The following tables were migrated from local to production:
- `companies` (53 rows)
- `contacts` (3005 rows)
- `jobs` (1436 rows)

Migration used CSV export/import to handle column order differences:
```bash
# Export from local with specific column order
PGPASSWORD=melting psql -h localhost -p 5432 -U melting -d melting_db \
  -c "\COPY (SELECT col1,col2,... FROM table) TO 'export.csv' WITH CSV HEADER"

# Import to Cloud SQL
PGPASSWORD="PROD_PASSWORD" psql -h localhost -p 5433 -U postgres -d melting_db \
  -c "\COPY table FROM 'export.csv' WITH CSV HEADER"
```

## Environment Variables in Production

Set via `--set-env-vars` in Cloud Build:
- `ENVIRONMENT=production`
- `FRONTEND_URL=https://melting.live`
- `GMAIL_REDIRECT_URI=https://melting.live/api/gmail/callback`
- `ENABLE_TEST_ENDPOINTS=0`

## Cloud Run Configuration

```yaml
min-instances: 0          # Scale to zero when idle (saves cost)
max-instances: 3          # Sufficient for ~100 users
memory: 8Gi              # LLM processing needs memory
cpu: 2                   # 2 vCPU
timeout: 300s            # Long timeout for API calls
concurrency: 80          # Requests per instance
port: 8080               # Cloud Run default
```

**Note:** Browser automation (Playwright) runs on the scraper GCE VM, not Cloud Run.

## Cost Estimate (MVP Scale)

| Service | Configuration | Est. Monthly Cost |
|---------|--------------|-------------------|
| Cloud Run | 0-3 instances, 8GB RAM, scales to zero | ~$15-25 |
| Cloud SQL | db-f1-micro (25 connections) | ~$9 |
| GCE VM (scraper) | e2-medium, SPOT provisioning | ~$5 |
| VPC Connector | 2-10 e2-micro instances | ~$7-10 |
| Artifact Registry | ~10 images (cleanup policy) | ~$2 |
| Secret Manager | 18+ secrets | <$1 |
| Cloud Build | E2_MEDIUM machine | ~$2-5/build |
| **Total** | | **~$45-55/month** |

## Post-Deployment Tasks (TODO)

After Cloud Build successfully deploys:

1. **Map Custom Domain**
   - Go to: https://console.cloud.google.com/run?project=melting-479219
   - Click `melting` service → Integrations → Custom Domains
   - Add `melting.live`
   - Add DNS records at domain registrar

2. **Update Gmail OAuth**
   - Go to: https://console.cloud.google.com/apis/credentials?project=melting-479219
   - Edit OAuth 2.0 Client ID
   - Add redirect URI: `https://melting.live/api/gmail/callback`

3. **Verify Deployment**
   - Test health endpoint: `https://YOUR_CLOUD_RUN_URL/health`
   - Test login flow
   - Test Gmail OAuth flow

## Troubleshooting

### View Cloud Run Logs
```bash
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=melting" \
  --project=melting-479219 --limit=50
```

### View Cloud Build Logs
https://console.cloud.google.com/cloud-build/builds?project=melting-479219

### Common Issues

**Container failed to start on port 8080**
- Check DB_HOST secret is set correctly
- Verify Cloud SQL connection string in cloudbuild.yaml
- Check Cloud Run logs for startup errors

**Permission denied errors in Cloud Build**
- Ensure service account has required roles:
  - `roles/logging.logWriter`
  - `roles/run.admin`
  - `roles/iam.serviceAccountUser`
  - `roles/artifactregistry.writer`
  - `roles/secretmanager.secretAccessor`

**Database connection failed**
- Verify `--set-cloudsql-instances` is set in deploy command
- Check VPC connector is created and referenced

## Useful Commands

```bash
# Check Cloud Run service status
gcloud run services describe melting --region=us-central1 --project=melting-479219

# View secrets
gcloud secrets list --project=melting-479219

# Update a secret
echo -n "new_value" | gcloud secrets versions add SECRET_NAME --data-file=-

# Manually trigger deployment
gcloud builds submit --config=cloudbuild.yaml

# View Cloud SQL instances
gcloud sql instances list --project=melting-479219

# Connect to Cloud SQL
cloud-sql-proxy melting-479219:us-central1:melting-db --port=5433
```

## Service Accounts

### GitHub Actions Service Account
`github-actions@melting-479219.iam.gserviceaccount.com`

Used by GitHub Actions to submit Cloud Build jobs:
- `roles/cloudbuild.builds.editor` - Submit builds
- `roles/run.admin` - Deploy to Cloud Run
- `roles/iam.serviceAccountUser` - Act as service account
- `roles/storage.admin` - Cloud Build storage access
- `roles/artifactregistry.writer` - Push Docker images
- `roles/secretmanager.secretAccessor` - Access secrets

### Cloud Build Default Service Account
`905339220902@cloudbuild.gserviceaccount.com`

Used by Cloud Build during the build process:
- `roles/logging.logWriter` - Write build logs
- `roles/run.admin` - Deploy to Cloud Run
- `roles/iam.serviceAccountUser` - Act as service account
- `roles/artifactregistry.writer` - Push Docker images
- `roles/secretmanager.secretAccessor` - Access secrets

## Schema Note

The local development database had a `logo_s3_key` column in the `companies` table that wasn't in `create_database.sql`. This was added to production manually:
```sql
ALTER TABLE companies ADD COLUMN IF NOT EXISTS logo_s3_key TEXT;
```

Consider updating `scripts/create_database.sql` to include this column.
