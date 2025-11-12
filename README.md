# Melting.io

Job search automation platform with AI agents.

## Quick Start

```bash
# Setup
cp .env.example .env  # Configure DB credentials
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Database
./scripts/setup_test_database.sh

# Run
./run_dev_server.sh  # http://localhost:8000

# Test
./tests/run_tests.sh --module
```

## Architecture

**Domain-Driven Structure:**
- `core/` - Business logic (jobs, contacts, companies, messages, tracking, auth)
- `api/routes/` - FastAPI endpoints
- `core/dao/` - Database access layer

**Key Principles:**
- Async I/O everywhere (asyncpg, aiofiles, httpx)
- Strict layering: API ’ Manager ’ DAO ’ Storage
- Domain isolation: Each feature in own package

## Database Schema

**Dual-System Approach:**
1. `scripts/create_database.sql` - Current schema (for tests)
2. `scripts/migrations/` - Incremental upgrades (for production)

**When adding schema changes:**
1. Create migration: `v0.1.0_to_v0.2.0_description.sql`
2. Update `create_database.sql` with same changes
3. Update version number and history

## API Structure

```
POST /api/auth/register     - Create account
POST /api/auth/login        - Get session token
POST /api/auth/logout       - End session
GET  /api/auth/me          - Current user info
```

**Response Format:**
```json
{
  "status": "success|failed",
  "message": "...",
  "data": {...}
}
```

## Development

**Run server:** `./run_dev_server.sh`
**Run tests:** `./tests/run_tests.sh --module`
**Check logs:** `tail -f logs/server.log`

**Before coding:**
- Check actual method names/signatures
- Read error messages carefully
- Test incrementally

See `CLAUDE.md` for detailed architecture guidelines.

## Tech Stack

- FastAPI (async web framework)
- PostgreSQL (asyncpg)
- pytest (testing)
- bcrypt (password hashing)
