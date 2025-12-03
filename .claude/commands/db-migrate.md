# Database Migration

Create and run database migrations for Melting.io.

## Before You Start

**CRITICAL: Clarify what schema changes are needed before creating any migration!**

Ask the user:
1. What tables/columns are being added, modified, or removed?
2. Are there new indexes needed?
3. Are there any data transformations required?
4. What is the purpose of this migration?

## Setup

Activate the virtual environment from the project root:

```bash
source venv/bin/activate
```

Always run from the **root directory** (`/Users/daviscohen/projects/melting`).

## Migration Workflow

### Step 1: Determine the Next Version

Check the current latest migration to determine the next version number:

```bash
ls -la scripts/migrations/ | tail -5
```

Versions follow semantic versioning: `v0.15.0` → `v0.16.0`

### Step 2: Create the Migration File

**File naming convention:**
```
scripts/migrations/v{FROM}_to_v{TO}_{description}.sql
```

Example: `v0.15.0_to_v0.16.0_add_user_preferences.sql`

**CRITICAL: ONE migration file per version transition.** Never create multiple files for the same version (e.g., no `v0.16.0a`, `v0.16.0b`).

**Migration file template:**
```sql
-- Migration: v0.X.0 to v0.Y.0
-- Description: Brief description of changes
-- Date: YYYY-MM-DD

-- ============================================
-- SECTION HEADER (e.g., ADD NEW TABLE)
-- ============================================

-- Your SQL here
ALTER TABLE ... ;
CREATE INDEX ... ;

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.Y.0', 'Brief description of changes');
```

### Step 3: Update create_database.sql

**CRITICAL: The migration and `create_database.sql` MUST stay in sync!**

After creating the migration, apply the SAME changes to `scripts/create_database.sql`:

1. Update the version number at the top:
   ```sql
   -- Schema Version: v0.Y.0
   -- Last Updated: YYYY-MM-DD
   ```

2. Add entry to Version History comment block

3. Apply the actual schema changes (same as migration)

4. Update the final INSERT at the bottom:
   ```sql
   INSERT INTO schema_version (version, description)
   VALUES ('v0.Y.0', 'Description')
   ON CONFLICT DO NOTHING;
   ```

### Step 4: Run the Migration (Dev Database)

```bash
python scripts/run_migrations.py
```

This runs against `melting_db` (development). Check output for success/errors.

### Step 5: Update the Test Database

**CRITICAL: Test database uses `create_database.sql`, NOT migrations!**

After updating `create_database.sql`, rebuild the test database:

```bash
./scripts/setup_test_database.sh
```

This drops and recreates `melting_test` with the latest schema.

### Step 6: Verify Both Databases

```bash
# Check dev database version
psql -h localhost -U melting -d melting_db -c "SELECT version, description FROM schema_version ORDER BY applied_at DESC LIMIT 1;"

# Check test database version
psql -h localhost -U melting -d melting_test -c "SELECT version, description FROM schema_version ORDER BY applied_at DESC LIMIT 1;"
```

Both should show the same version.

## Two Separate Systems - Why?

| System | File | Purpose |
|--------|------|---------|
| **Migrations** | `scripts/migrations/v*.sql` | Upgrade existing production databases (preserves data) |
| **Current Schema** | `scripts/create_database.sql` | Fresh installs, test database (clean slate) |

**Both MUST be kept in sync!**

## Common Patterns

### Adding a Column
```sql
ALTER TABLE users ADD COLUMN IF NOT EXISTS new_column VARCHAR(255);
```

### Adding an Index
```sql
CREATE INDEX IF NOT EXISTS idx_users_new_column ON users(new_column);
```

### Adding a Table
```sql
CREATE TABLE new_table (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    -- columns...
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Don't forget the update trigger!
CREATE TRIGGER update_new_table_updated_at
    BEFORE UPDATE ON new_table
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();
```

### Renaming a Column
```sql
ALTER TABLE users RENAME COLUMN old_name TO new_name;
-- Also update any indexes referencing the old name
DROP INDEX IF EXISTS idx_users_old_name;
CREATE INDEX idx_users_new_name ON users(new_name);
```

## Checklist Before Committing

- [ ] Migration file created with correct naming: `v{FROM}_to_v{TO}_{desc}.sql`
- [ ] Migration includes `INSERT INTO schema_version` at the end
- [ ] `create_database.sql` updated with same changes
- [ ] Version number updated in `create_database.sql` header
- [ ] Version history comment updated in `create_database.sql`
- [ ] `python scripts/run_migrations.py` runs successfully
- [ ] `./scripts/setup_test_database.sh` runs successfully
- [ ] Both databases show same version

## Troubleshooting

### Migration failed
Check the error output. Common issues:
- Syntax error in SQL
- Column/table already exists (use `IF NOT EXISTS`)
- Foreign key constraint violation

### Version mismatch between dev and test
```bash
# Rebuild test database from create_database.sql
./scripts/setup_test_database.sh
```

### Check current database state
```bash
psql -h localhost -U melting -d melting_db -c "\dt"  # List tables
psql -h localhost -U melting -d melting_db -c "\d users"  # Describe table
```

## If Anything Is Unclear

**STOP and ask the user!** Database migrations are critical - it's better to clarify than to create an incorrect migration that could cause data issues.
