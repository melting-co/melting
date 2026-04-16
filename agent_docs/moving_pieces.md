# Moving Pieces

Complete overview of Melting's services, components, and how they connect.

## System Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND                                    │
│  React + TypeScript (Vite)                                              │
│  Deployed: Vercel                                                       │
│  URL: melting.live                                                      │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ HTTPS
                                     ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                           BACKEND API                                    │
│  FastAPI (Python)                                                       │
│  Deployed: Cloud Run                                                    │
│  URL: api.melting.live                                                  │
│                                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │
│  │ API Routes  │  │  Managers   │  │    DAOs     │  │ Connectors  │    │
│  │ /api/*      │─▶│  Business   │─▶│  Database   │  │  External   │    │
│  │             │  │   Logic     │  │   Access    │  │   APIs      │    │
│  └─────────────┘  └─────────────┘  └──────┬──────┘  └──────┬──────┘    │
└────────────────────────────────────────────┼───────────────┼────────────┘
                                             │               │
        ┌────────────────────────────────────┼───────────────┼────────────┐
        │                                    │               │            │
        ▼                                    ▼               ▼            ▼
┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
│  Cloud SQL    │  │   Apollo.io   │  │   Gmail API   │  │     GCS       │
│  PostgreSQL   │  │  Enrichment   │  │    OAuth      │  │   Storage     │
│               │  │               │  │               │  │               │
│  melting_db   │  │  Contacts     │  │  Send emails  │  │  Resumes      │
│               │  │  Companies    │  │  Read replies │  │  Content      │
└───────────────┘  └───────────────┘  └───────────────┘  └───────────────┘
```

## Services

### 1. Frontend (Vercel)

| Aspect | Detail |
|--------|--------|
| Location | `frontend/` |
| Stack | React, TypeScript, Vite, TailwindCSS |
| Deployment | Vercel (auto-deploy on push to main) |
| URL | `melting.live` |

### 2. Backend API (Cloud Run)

| Aspect | Detail |
|--------|--------|
| Location | `src/melting/` |
| Stack | FastAPI, Python 3.12, asyncpg |
| Deployment | Cloud Run (via Cloud Build) |
| URL | `api.melting.live` |
| Database | Cloud SQL PostgreSQL |

### 3. MCP Server (Cloud Run)

| Aspect | Detail |
|--------|--------|
| Location | `src/melting/mcp_server/` |
| Stack | FastMCP, Python |
| Purpose | Claude Code integration |
| Auth | OAuth 2.1 or dev token |

Provides tools for Claude to:
- Search/track companies, jobs, contacts
- Manage outreach sequences
- Auto-apply via Chrome extension

### 4. Scraper Service (GCE VM)

| Aspect | Detail |
|--------|--------|
| Location | `services/scraper-v2/` |
| Stack | FastAPI, Patchright, browserforge |
| Deployment | GCE VM (Docker + Xvfb) |
| Purpose | Job discovery |

**ATS Connectors:** Greenhouse, Lever, Ashby, Dover, YC, Workday, Welcome to the Jungle

Communication flow:
1. Backend calls `POST /queue/career` with company details + webhook URL
2. Scraper processes (ATS HTTP API or Patchright browser + LLM extraction)
3. Scraper POSTs HMAC-signed results to `/api/internal/scraper/jobs`

### 5. Agent Chat System (Backend)

| Aspect | Detail |
|--------|--------|
| Location | `src/melting/core/agent/` |
| Stack | Anthropic Managed Agents SDK (beta) |
| Purpose | Claude-powered chat with tool use |
| SSE | `infra/agent_sse.py` — multiplexed event stream |

Users chat with Claude agents via the Studio UI. Each chat session maps to an Anthropic Managed Agent session. Agents can call MCP tools (company search, job tracking, etc). Runs are credit-tracked per-user and globally.

### 6. Chrome Extension

| Aspect | Detail |
|--------|--------|
| Location | `extension/` |
| Stack | Manifest V3, vanilla JS |
| Purpose | Auto-apply automation |

Connects to backend via WebSocket for:
- Form extraction
- Field filling
- Application submission

### 7. Content CMS (GCS)

| Aspect | Detail |
|--------|--------|
| Location | `content/` |
| Storage | GCS bucket `melting-io-content` |
| Purpose | Changelog, blog posts |

Static JSON/markdown served directly from GCS.

## External Services

| Service | Purpose | Rate Limited |
|---------|---------|--------------|
| Apollo.io | Company/contact enrichment | Yes (monthly quota) |
| Gmail API | Send/receive emails | Yes (daily quota) |
| OpenAI | LLM for text generation | Yes (usage-based) |
| Anthropic | LLM + Managed Agents (Claude) | Yes (usage-based, credit-tracked) |
| Sentry | Error tracking, monitoring | No |

## Databases

### Cloud SQL (Production)

```
Instance: melting-db
Database: melting_db
User: melting
Region: us-central1
```

### Local Development

```
Database: melting_db
Port: 5432
User: melting
```

### Test Database

```
Database: melting_test_v2
Script: ./scripts/setup_test_database.sh
```

## Storage Buckets (GCS)

| Bucket | Purpose | Access |
|--------|---------|--------|
| `melting-io-user-data` | Resumes, user files | Private |
| `melting-io-content` | Changelog, blog | Public |

## Secrets (Secret Manager)

| Secret | Purpose |
|--------|---------|
| `DATABASE_URL` | PostgreSQL connection |
| `JWT_SECRET` | Auth token signing |
| `APOLLO_API_KEY` | Apollo.io enrichment |
| `GMAIL_CLIENT_ID` | Gmail OAuth |
| `GMAIL_CLIENT_SECRET` | Gmail OAuth |
| `OPENAI_API_KEY` | LLM operations |
| `ANTHROPIC_API_KEY` | Managed Agents + LLM |
| `SENTRY_DSN` | Error tracking |
| `SCRAPER_AUTH_TOKEN` | Scraper service auth |
| `SCRAPER_WEBHOOK_SECRET` | Webhook HMAC signing |

## Deployment Flow

### Backend (Cloud Run)

```
Push to main → Cloud Build → Build image → Deploy to Cloud Run
```

### Frontend (Vercel)

```
Push to main → Vercel auto-deploys
```

### Scraper (GCE)

```
./services/scraper-v2/deploy/deploy.sh → Build → Push to GCR → SSH + restart
```

## Ports (Local Dev)

Backend API, Frontend (Vite), and Scraper each run on their own port. `./scripts/run_dev_server.sh` auto-detects free ports so multiple worktrees can run simultaneously — check the script output for actual URLs (defaults: backend 8000, frontend 5174, scraper 8001).

## Key Integrations

### Backend ↔ Scraper

- Backend calls scraper `POST /queue/career` to queue jobs
- Scraper POSTs HMAC-signed results to `/api/internal/scraper/jobs`

### Backend ↔ Extension

- WebSocket connection for real-time commands
- Extension extracts forms, fills fields, submits

### Backend ↔ MCP Server

- Shared codebase (same deployment)
- MCP tools call managers directly
