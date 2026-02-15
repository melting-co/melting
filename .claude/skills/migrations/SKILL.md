---
name: migrations
description: Database migration workflow. Use when adding tables, columns, or modifying schema.
---

# Database Migrations

STARTER_CHARACTER = 🗃️

## Two Systems

Melting has **two** schema systems that must stay in sync:

| File | Purpose | When Used |
|------|---------|-----------|
| `scripts/create_database.sql` | Full current schema | Fresh installs, test DB setup |
| `scripts/migrations/v{X}_to_v{Y}_*.sql` | Incremental changes | Production upgrades |

## Migration Workflow

### Step 1: Create Migration File

Create `scripts/migrations/v{current}_to_v{next}_{description}.sql`:

```sql
-- Migration: v2.8.0 to v2.9.0
-- Description: Add foo_column to companies
-- Date: 2026-02-15

ALTER TABLE companies ADD COLUMN foo_column VARCHAR(100);

-- Update schema version
UPDATE schema_version SET version = '2.9.0', updated_at = NOW();
```

### Step 2: Update create_database.sql

Apply the **same changes** to `scripts/create_database.sql`:

1. Add the new column/table in the appropriate section
2. Update the version header comment
3. Add version history entry

```sql
-- Schema Version: v2.9.0
-- Last Updated: 2026-02-15
--
-- Version History:
-- v2.9.0 - Add foo_column to companies
-- v2.8.0 - ...
```

### Step 3: Reset Test Database

```bash
./scripts/setup_test_database.sh
```

### Step 4: Run Tests

```bash
./tests/run_tests.sh
```

## Migration Naming

Format: `v{from}_to_v{to}_{description}.sql`

Examples:
- `v2.8.0_to_v2.9.0_add_foo_column.sql`
- `v2.9.0_to_v2.10.0_create_bar_table.sql`

**Rules:**
- ONE migration file per version transition
- Sequential version numbers (no gaps)
- Lowercase, underscores in description

## Production Migration

```bash
python scripts/run_migrations.py
```

This applies all pending migrations in order.

## Common Patterns

### Add Column

```sql
ALTER TABLE companies ADD COLUMN new_col VARCHAR(100);
```

### Add Column with Default

```sql
ALTER TABLE companies ADD COLUMN status VARCHAR(20) DEFAULT 'active';
```

### Create Table

```sql
CREATE TABLE new_table (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Add Index

```sql
CREATE INDEX idx_companies_domain ON companies(domain);
```

### Add Foreign Key

```sql
ALTER TABLE jobs ADD CONSTRAINT fk_jobs_company
    FOREIGN KEY (company_id) REFERENCES companies(id);
```

## Checklist

- [ ] Migration file created in `scripts/migrations/`
- [ ] `create_database.sql` updated with same changes
- [ ] Version header updated in `create_database.sql`
- [ ] Test database reset: `./scripts/setup_test_database.sh`
- [ ] Tests passing: `./tests/run_tests.sh`
