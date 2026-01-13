# Melting V2 Server & CI/CD Guide

## Overview

Melting V2 uses a two-server architecture for development and a single-server deployment for production.

| Environment | Frontend | Backend | URL |
|-------------|----------|---------|-----|
| Development | Vite dev server (5174) | FastAPI (8000) | http://localhost:5174 |
| Production | Static files served by backend | FastAPI (8000) | http://localhost:8000 |

---

## Development

### Quick Start

```bash
./scripts/run_dev_server_v2.sh
```

This starts:
- **Backend** on `http://localhost:8000` (FastAPI with hot reload)
- **Frontend** on `http://localhost:5174` (Vite dev server with HMR)

The Vite dev server proxies `/api/*` requests to the backend (configured in `frontend_v2/vite.config.ts`).

### Options

```bash
./scripts/run_dev_server_v2.sh [options]

Options:
  --backend-only    Only start backend (skip frontend)
  --debug-logs      Enable debug logging
  --no-reload       Disable hot reload
```

### Logs

```bash
tail -f logs/server.log      # Backend logs
tail -f logs/frontend.log    # Frontend logs
tail -f logs/*.log           # Both
```

### Why Two Servers?

1. **Hot Module Replacement (HMR)** - Instant UI updates without page refresh
2. **Faster iteration** - No full rebuild on every change
3. **Industry standard** - How most React + API projects work

---

## Production / CI/CD

### Build Process

```bash
# 1. Build frontend (creates static files)
cd frontend_v2
npm run build
# Output: frontend_v2/build/

# 2. Start backend (serves static files)
python src/melting_v2/api/servers/main.py
```

### How It Works

1. `npm run build` compiles React app to `frontend_v2/build/`
2. FastAPI serves static files from `frontend_v2/build/` (see `src/melting_v2/api/routes/frontend.py`)
3. Single server handles both API and frontend on port 8000

### CI/CD Pipeline Steps

```yaml
# Example GitHub Actions / Cloud Build steps
steps:
  # 1. Install dependencies
  - run: pip install -r requirements.txt
  - run: cd frontend_v2 && npm ci

  # 2. Build frontend
  - run: cd frontend_v2 && npm run build

  # 3. Run tests
  - run: ./tests/run_tests.sh

  # 4. Deploy (backend serves frontend_v2/build/)
  - run: # deploy to GCP/AWS/etc
```

### Docker (if applicable)

```dockerfile
# Build stage - frontend
FROM node:20 AS frontend-build
WORKDIR /app/frontend_v2
COPY frontend_v2/package*.json ./
RUN npm ci
COPY frontend_v2/ ./
RUN npm run build

# Runtime stage
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src/ ./src/
COPY --from=frontend-build /app/frontend_v2/build ./frontend_v2/build
CMD ["python", "src/melting_v2/api/servers/main.py"]
```

---

## Architecture Diagram

```
DEVELOPMENT:
┌─────────────────┐     ┌─────────────────┐
│   Browser       │     │   Browser       │
│   (localhost:   │────→│   DevTools      │
│    5174)        │     │   (HMR)         │
└────────┬────────┘     └─────────────────┘
         │
         │ /api/* proxy
         ▼
┌─────────────────┐     ┌─────────────────┐
│  Vite Dev       │     │  FastAPI        │
│  Server         │────→│  Backend        │
│  (5174)         │     │  (8000)         │
└─────────────────┘     └─────────────────┘


PRODUCTION:
┌─────────────────┐
│   Browser       │
│   (any port)    │
└────────┬────────┘
         │
         │ all requests
         ▼
┌─────────────────────────────────────┐
│         FastAPI Backend             │
│         (port 8000)                 │
├─────────────────────────────────────┤
│  /api/*  → API routes               │
│  /*      → frontend_v2/build/       │
└─────────────────────────────────────┘
```

---

## Key Files

| File | Purpose |
|------|---------|
| `scripts/run_dev_server_v2.sh` | Development server script |
| `frontend_v2/vite.config.ts` | Vite config with proxy settings |
| `frontend_v2/package.json` | Frontend build scripts |
| `src/melting_v2/api/routes/frontend.py` | Static file serving for production |
| `src/melting_v2/api/servers/main.py` | FastAPI application entry point |

---

## Environment Variables

```bash
# .env
DB_NAME=melting_v2_db          # Must be set for V2
SERVER_HOST=0.0.0.0            # Optional, default: 0.0.0.0
SERVER_PORT=8000               # Optional, default: 8000
LOG_LEVEL=INFO                 # Optional, default: INFO
RELOAD=true                    # Optional, default: true (dev only)
```

---

## Troubleshooting

### Backend won't start
```bash
tail -20 logs/server.log
# Common issues: DB connection, missing env vars
```

### Frontend won't start
```bash
tail -20 logs/frontend.log
# Common issues: Missing node_modules, port conflict
```

### Port already in use
```bash
# Kill processes on ports
lsof -ti:8000 | xargs kill -9
lsof -ti:5174 | xargs kill -9
```

### Frontend can't reach backend
- Check backend is running: `curl http://localhost:8000/health`
- Check proxy config in `frontend_v2/vite.config.ts`
