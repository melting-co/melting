---
name: database-changes
description: Database schema changes and migrations. Use when adding tables, columns, indexes, or modifying database schema.
---

# Database Changes

STARTER_CHARACTER = 🗄️

## Two Separate Systems

1. **`scripts/create_database.sql`** - The current complete schema
   - Used for: Fresh installs, test database setup
   - Contains the LATEST schema directly

2. **`scripts/migrations/`** - Version-to-version upgrades
   - Used for: Upgrading existing production databases
   - Preserves data while applying changes

## Critical Rule: Update BOTH Files

When adding schema changes, you MUST update BOTH:

1. **Create migration file**: `scripts/migrations/v0.1.0_to_v0.2.0_add_table.sql`
2. **Update `create_database.sql`**: Apply the same changes
3. **Update version** at top of `create_database.sql`

## Migration File Rules

- **ONE migration file per version**: Each version transition has exactly ONE file
- **Never create multiple files for same transition**: Causes migrations to be skipped
- **Sequential versions**: v0.1.0, v0.2.0, v0.3.0 (not v0.2.0a, v0.2.0b)
- **Naming**: `v{from}_to_v{to}_{description}.sql`

## Example Workflow

Adding a new `iep_goals` table:

```sql
-- 1. Create: scripts/migrations/v0.1.0_to_v0.2.0_add_iep_goals.sql
CREATE TABLE iep_goals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_iep_goals_student ON iep_goals(student_id);
```

```sql
-- 2. Update: scripts/create_database.sql
-- Add the same table definition in the appropriate section
-- Update version comment at top: -- Version: 0.2.0
```

## Running Migrations

```bash
# Fresh install (test)
./scripts/setup_test_database.sh   # Runs create_database.sql

# Upgrade existing database
python scripts/run_migrations.py   # Applies migrations incrementally
```

## Common Mistakes

- ❌ Creating migration but forgetting create_database.sql
- ❌ Multiple migration files for same version transition
- ❌ Running migrations on fresh database (use create_database.sql instead)
- ❌ Forgetting indexes on foreign keys
