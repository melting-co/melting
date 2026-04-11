# Developer Setup

Guide for setting up the Melting development environment.

## Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL 14+
- Git

## Quick Start

```bash
# 1. Clone the repository
git clone git@github.com:your-org/melting.git
cd melting

# 2. Create Python virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# Edit .env with your API keys (see Environment Variables below)

# 5. Set up the database
./scripts/setup_test_database.sh

# 6. Install frontend dependencies
cd frontend && npm install && cd ..

# 7. Start the development server
./scripts/run_dev_server.sh
```

Ports are auto-detected — check the script output for actual URLs (defaults: backend 8000, frontend 5174).

## Environment Variables

Copy `.env.example` to `.env` and configure:

### Required

```bash
# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=melting_v2_db
DB_USER=your_postgres_user
DB_PASSWORD=your_postgres_password

# Authentication
JWT_SECRET_KEY=generate-a-random-secret
MELTING_MASTER_KEY=generate-another-random-secret

# LLM (required for AI features)
OPENAI_API_KEY=sk-...
```

### Optional

```bash
# Apollo.io (for company/contact enrichment)
APOLLO_API_KEY=...

# Anthropic (for Claude-powered research)
ANTHROPIC_API_KEY=sk-ant-...

# Gmail (for email sending - requires OAuth setup)
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...

# Scraper microservice (for job discovery)
SCRAPER_SERVICE_URL=http://localhost:8001
SCRAPER_AUTH_TOKEN=dev-token
SCRAPER_WEBHOOK_SECRET=dev-webhook-secret
```

## Database Setup

### Development Database

```bash
# Create the database
createdb melting_v2_db

# Run migrations
python scripts/run_migrations.py

# (Optional) Seed with test data
python scripts/seed_dev_data.py
```

### Test Database

Tests use a separate database (`melting_test`) that's created automatically:

```bash
./scripts/setup_test_database.sh
```

## Running the Application

### Development Server

```bash
./scripts/run_dev_server.sh
```

This starts backend + frontend with auto-detected ports (defaults: 8000, 5174). Multiple worktrees can run simultaneously — each gets its own ports.

### Full Stack (with scraper + MCP tunnel)

```bash
./scripts/run_dev_server.sh --with-scraper --with-tunnel --mcp-dev
```

This also starts the scraper service and a cloudflare tunnel, then updates Claude Desktop's MCP config automatically.

### Running Services Separately

```bash
# Backend only
uvicorn src.melting.api.servers.main:app --reload --port 8000

# Frontend only
cd frontend && npm run dev

# Scraper service (in separate terminal)
cd services/scraper-v2 && source venv/bin/activate && python -m src.app
```

## Running Tests

```bash
# All tests
./tests/run_tests.sh

# Specific test file
./tests/run_tests.sh --test test_companies_dao

# Specific test function
./tests/run_tests.sh --test test_companies_dao:test_create

# With coverage report
./tests/run_tests.sh --coverage

# Integration tests only
./tests/run_tests.sh --integration
```

Test logs are written to `logs/test_server.log`.

## Linting & Type Checking

```bash
# Run all linters
./scripts/run_all_linters.sh

# Auto-fix issues
./scripts/run_all_linters.sh --fix

# Individual tools
ruff check src/
mypy src/
bandit -r src/
```

## Chrome Extension

For local extension development:

1. Go to `chrome://extensions`
2. Enable "Developer mode"
3. Click "Load unpacked"
4. Select the `extension/` directory
5. Set the dev port in the popup (default: 8000)

See [extension.md](extension.md) for detailed extension documentation.

## Project Structure

```
melting/
├── src/melting/          # Backend Python code
│   ├── api/              # FastAPI routes
│   ├── core/             # Business logic (managers, DAOs)
│   ├── connectors/       # External API clients
│   ├── infra/            # Infrastructure (database, logging)
│   └── mcp_server/       # MCP server for Claude
├── frontend/             # React + TypeScript frontend
├── extension/            # Chrome extension
├── services/scraper/     # Job discovery microservice
├── tests/                # Test suite
├── scripts/              # Development scripts
├── docs/                 # Detailed documentation
└── agent_docs/           # Quick reference for AI agents
```

## Common Issues

### Database Connection Errors

```
could not connect to server: Connection refused
```

- Ensure PostgreSQL is running: `pg_isready`
- Check DB_HOST, DB_PORT, DB_USER, DB_PASSWORD in `.env`

### Import Errors

```
ModuleNotFoundError: No module named 'melting'
```

- Ensure you've activated the virtual environment
- Run `pip install -e .` to install the package in development mode

### Frontend Build Errors

```
EACCES: permission denied
```

- Delete `node_modules` and reinstall: `rm -rf frontend/node_modules && cd frontend && npm install`

### MCP Connection Issues

- Ensure `MCP_USER_ID` is set to a valid user ID
- Check that the user exists in the database

## Next Steps

- Read [CLAUDE.md](../CLAUDE.md) for architecture overview and coding standards
- Check [agent_docs/](../agent_docs/) for quick reference documentation
- Review [testing.md](testing.md) for testing conventions
- See [deployment.md](deployment.md) for deployment procedures
