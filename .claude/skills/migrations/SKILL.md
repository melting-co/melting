---
name: migrations
description: Use when adding tables, columns, indexes, or modifying database schema. Forward-only SQL migrations with semantic versioning. Always update both the migration file and create_database.sql.
---

# Database Migrations

STARTER_CHARACTER = 🗃️

When starting, announce: "🗃️ Using MIGRATIONS skill — Writing schema migration"

## Pre-check

1. Read `scripts/create_database.sql` header to find the current schema version
2. Check `scripts/migrations/` for the latest migration file to confirm

## Schema Source of Truth

`scripts/create_database.sql` is the source of truth. Always check it before writing migrations.

## Two Files, Always

Every schema change requires updating **both**:

| File | Purpose | Used by |
|------|---------|---------|
| `scripts/migrations/v{from}_to_v{to}_{desc}.sql` | Incremental upgrade | Production (existing data) |
| `scripts/create_database.sql` | Full current schema | Fresh installs, test DB |

## Migration File Format

**Naming:** `v{current}_to_v{next}_{description}.sql`

```sql
-- Migration: v2.16.0 to v2.17.0
-- Description: Add status column to contacts
-- Date: 2026-04-08

ALTER TABLE contacts ADD COLUMN status VARCHAR(20) DEFAULT 'active';

CREATE INDEX idx_contacts_status ON contacts(status);
```

**Rules:**
- **Forward-only** — no rollback, no `DROP` unless truly removing something
- ONE migration file per version transition (duplicates cause the runner to fail)
- Semantic versioning: increment the minor version (2.16.0 → 2.17.0)
- SQL only — use Python migrations (`.py`) only when SQL can't do the job (data transformations requiring code logic)
- Migrations run inside a transaction (BEGIN/COMMIT) automatically — don't add your own
- Don't include `UPDATE schema_migrations` — the runner handles version tracking

## Process

### Step 1: Determine Next Version

```bash
ls scripts/migrations/ | tail -3
```

Find the latest `v{X}_to_v{Y}` file. Your new migration goes from `v{Y}` to `v{Y+1}`.

### Step 2: Write Migration File

Create `scripts/migrations/v{from}_to_v{to}_{description}.sql`.

### Step 3: Update create_database.sql

Apply the **same changes** to `scripts/create_database.sql`:
- Add the new column/table/index in the appropriate section
- Update the version header comment at the top
- Add to the version history

### Step 4: Reset Test Database and Run Tests

```bash
source venv/bin/activate
./scripts/setup_test_database.sh
./tests/run_tests.sh
```

## Common Patterns

```sql
-- Add column
ALTER TABLE companies ADD COLUMN website VARCHAR(500);

-- Add column with default
ALTER TABLE jobs ADD COLUMN status VARCHAR(20) DEFAULT 'active';

-- Create table (use gen_random_uuid, not uuid_generate_v4)
CREATE TABLE new_table (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Add index
CREATE INDEX idx_companies_domain ON companies(domain);

-- Add foreign key
ALTER TABLE jobs ADD CONSTRAINT fk_jobs_company
    FOREIGN KEY (company_id) REFERENCES companies(id);

-- Add unique constraint
ALTER TABLE contacts ADD CONSTRAINT uq_contacts_email
    UNIQUE (user_id, email);
```

## Checklist

- [ ] Migration file created in `scripts/migrations/`
- [ ] `create_database.sql` updated with same changes
- [ ] Version header updated in `create_database.sql`
- [ ] Test database reset: `./scripts/setup_test_database.sh`
- [ ] Tests pass: `./tests/run_tests.sh`
- [ ] No duplicate version transition
