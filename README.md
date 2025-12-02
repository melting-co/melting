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
- **Apollo Integration**: Company enrichment, job discovery, contact search with two-level credit system
- **Contact Discovery**: Search people (free) → enrich contacts (paid) workflow
- **AI Agents**: LangChain-powered agents for job search, lead generation, research
- **Rate Limiting**: Built-in Apollo & OpenAI usage tracking with per-user quotas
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
./tests/run_tests.sh --e2e --test test_apollo_integration:test_search_contacts  # Specific test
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

## Apollo.io Integration

Melting.io integrates with Apollo.io for company enrichment and contact discovery. **Version:** v0.6.0

### Features
- **Company Enrichment**: Revenue, funding, employee count, tech stack (1 credit)
- **Job Discovery**: Find open positions via Apollo's database (1 credit)
- **Contact Search**: Free search to browse candidates, selective enrichment (1 credit/contact)
- **Two-Level Credit System**: Global limit (1000/mo) + per-user quotas (200/mo) for fair distribution

### Quick Example
```bash
# Check your remaining credits
curl http://localhost:8000/api/users/me/apollo-credits \
  -H "Authorization: Bearer ${TOKEN}"

# Enrich a company (1 credit)
curl -X POST http://localhost:8000/api/companies/${COMPANY_ID}/enrich-apollo \
  -H "Authorization: Bearer ${TOKEN}"

# Search people for free (0 credits)
curl -X POST http://localhost:8000/api/contacts/search-apollo \
  -H "Authorization: Bearer ${TOKEN}" \
  -d '{"person_titles": ["Engineering Manager"]}'
```

### Configuration
```bash
# .env
APOLLO_API_KEY=your_apollo_api_key
APOLLO_MONTHLY_CREDITS=1000       # Total pool for organization
APOLLO_PER_USER_CREDITS=200       # Each user's equal quota
```

**📚 Full Documentation:** See [`docs/apollo_integration.md`](docs/apollo_integration.md) for complete API reference, workflows, and best practices.

---

## Key Documentation

- **`CLAUDE.md`** - Architecture guidelines & coding principles
- **`docs/apollo_integration.md`** - Apollo.io integration guide (API reference, credit system, workflows)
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



