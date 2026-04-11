---
name: migrations
description: Use when adding tables, columns, indexes, or modifying database schema. Forward-only SQL migrations with semantic versioning. Always update both the migration file and create_database.sql.
---

# Database Migrations

STARTER_CHARACTER = 🗃️

When starting, announce: "🗃️ Using MIGRATIONS skill — Writing schema migration"

## Pre-check

1. Read `scripts/create_database.sql` header to find the current schema version
2. Read 2-3 existing migrations in `scripts/migrations/` to match format
3. Check the schema source of truth before writing any SQL

## Rules

- **Forward-only** — no rollback, no `DROP` unless truly removing something
- **Two files always** — migration file AND `create_database.sql` get the same changes
- **One migration per version** — duplicates cause the runner to fail
- Semantic versioning: increment the minor version (2.16.0 → 2.17.0)
- SQL only — use Python migrations (`.py`) only when SQL can't do the job
- Don't add BEGIN/COMMIT (runner handles transactions) or UPDATE schema_migrations (runner handles versioning)

## Process

### Step 1: Determine Next Version

```bash
ls scripts/migrations/ | tail -3
```

Find the latest `v{X}_to_v{Y}` file. Your new migration goes from `v{Y}` to `v{Y+1}`.

### Step 2: Write Migration File

Create `scripts/migrations/v{from}_to_v{to}_{description}.sql` with header:

```sql
-- Migration: v{from} to v{to}
-- Description: {what this migration does}
-- Date: {date}
```

### Step 3: Update create_database.sql

Apply the **same changes** to `scripts/create_database.sql`:
- Add the new column/table/index in the appropriate section
- Update the version header comment at the top

### Step 4: Reset Test Database and Run Tests

```bash
source venv/bin/activate
./scripts/setup_test_database.sh
./tests/run_tests.sh
```

## Checklist

- [ ] Migration file created in `scripts/migrations/`
- [ ] `create_database.sql` updated with same changes
- [ ] Version header updated in `create_database.sql`
- [ ] Test database reset: `./scripts/setup_test_database.sh`
- [ ] Tests pass: `./tests/run_tests.sh`
- [ ] No duplicate version transition
