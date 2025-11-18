# Melting.io

AI-powered job search automation platform. Scrapes jobs from company career pages, finds hiring managers via Apollo.io, and generates personalized outreach.

## Quick Start

```bash
# 1. Install dependencies
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env: Add DB credentials, OpenAI API key, Apollo API key

# 3. Setup database
./scripts/setup_test_database.sh

# 4. Run server
./run_dev_server.sh  # http://localhost:8000

# 5. Run tests
./tests/run_tests.sh
```

## Core Features

- **Job Scraping**: Greenhouse, Ashby, Lever integrations
- **Contact Discovery**: Apollo.io API with aggressive caching (80-90% cost savings)
- **AI Agents**: LangChain-powered agents for job search, lead generation, research
- **Rate Limiting**: Built-in Apollo & OpenAI usage tracking
- **Application Tracking**: Kanban-style pipeline management

## Tech Stack

- **Backend**: FastAPI (async), PostgreSQL (asyncpg), Celery
- **AI/ML**: LangChain, OpenAI GPT-4, Claude (Anthropic)
- **Integrations**: Apollo.io (contacts), Greenhouse/Ashby/Lever (jobs)
- **Testing**: pytest (module + E2E tests)

## Development Commands

```bash
./run_dev_server.sh              # Start dev server
./tests/run_tests.sh             # Run all tests
./tests/run_tests.sh --module    # Module tests only
tail -f logs/server.log          # View logs
python scripts/run_migrations.py # Run database migrations
./scripts/backup_database.sh     # Backup database
```

## Project Structure

```
src/melting/
├── core/               # Business logic (domain-driven)
│   ├── jobs/          # Job search & scraping
│   ├── companies/     # Company management
│   ├── contacts/      # Contact discovery (Apollo)
│   ├── messages/      # Email drafting & tracking
│   └── auth/          # Authentication
├── api/routes/        # FastAPI endpoints
├── connectors/        # External APIs (Apollo, OpenAI)
└── agents/            # LangChain agents
```

## Key Documentation

- **`CLAUDE.md`** - Architecture guidelines & coding principles
- **`DATABASE_BACKUP.md`** - Backup & restore procedures
- **`scripts/create_database.sql`** - Current database schema
- **`scripts/migrations/`** - Incremental schema upgrades

## Architecture Principles

- **Async everywhere**: All I/O uses async/await (asyncpg, httpx)
- **Strict layering**: API → Manager → DAO → Storage
- **Domain-driven**: Features organized by domain, not layer
- **Fail fast**: No fallbacks or silent errors
- **DB-first caching**: Check database before external APIs

See `CLAUDE.md` for detailed guidelines.
