# V1 Cleanup & V2 Rename Plan

## Overview

Archive v1 code outside the repo and rename v2 directories to remove the `_v2` suffix.

## Phase 1: Archive V1 Code

Move v1 code outside the repo to `~/archives/melting-v1/`:

```bash
# Create archive directory
mkdir -p ~/archives/melting-v1

# Move v1 directories
mv frontend/ ~/archives/melting-v1/
mv src/melting/ ~/archives/melting-v1/src-melting/
mv tests/ ~/archives/melting-v1/

# Also archive v1-specific scripts/configs
mv scripts/create_database.sql ~/archives/melting-v1/
mv scripts/setup_test_database.sh ~/archives/melting-v1/
mv scripts/run_dev_server.sh ~/archives/melting-v1/
```

## Phase 2: Rename V2 Directories

```bash
# Rename directories
mv frontend_v2/ frontend/
mv src/melting_v2/ src/melting/
mv tests_v2/ tests/

# Rename scripts
mv scripts/create_database_v2.sql scripts/create_database.sql
mv scripts/setup_test_database_v2.sh scripts/setup_test_database.sh
mv scripts/run_dev_server_v2.sh scripts/run_dev_server.sh
```

## Phase 3: Update Python Imports

All `melting_v2` imports need to become `melting`.

### Files to update:

**src/melting/ (all Python files)**
- `from melting_v2.` → `from melting.`
- `import melting_v2.` → `import melting.`

**tests/ (all test files)**
- `from melting_v2.` → `from melting.`
- `os.environ["DB_NAME"] = "melting_test_v2"` → `os.environ["DB_NAME"] = "melting_test"`

**scripts/**
- `run_dev_server.sh`: Update PYTHONPATH and module references
- `run_tests.sh`: Update paths and coverage target
- `setup_test_database.sh`: Update database name references

### Automated approach:

```bash
# Find and replace in Python files
find src/melting tests -name "*.py" -exec sed -i '' 's/melting_v2/melting/g' {} +

# Update shell scripts
sed -i '' 's/melting_v2/melting/g' scripts/*.sh
sed -i '' 's/melting_test_v2/melting_test/g' scripts/*.sh
sed -i '' 's/frontend_v2/frontend/g' scripts/*.sh
sed -i '' 's/tests_v2/tests/g' scripts/*.sh
```

## Phase 4: Update Configuration Files

### pyproject.toml / setup.py
- Update package name if present
- Update paths

### .github/workflows/ (CI/CD)
- Update paths from `frontend_v2/` → `frontend/`
- Update paths from `src/melting_v2/` → `src/melting/`
- Update paths from `tests_v2/` → `tests/`
- Update database name from `melting_test_v2` → `melting_test`

### Docker / deployment configs
- Update any references to v2 paths

## Phase 5: Update Frontend

### package.json
- Check for any `melting_v2` references in API URLs

### vite.config.ts / tsconfig.json
- Update paths if needed

### API endpoint references
- Should be fine (uses relative `/api/` paths)

## Phase 6: Database Rename (Optional)

If you want to rename the databases too:

```sql
-- Development database
ALTER DATABASE melting_db_v2 RENAME TO melting_db;

-- Test database
ALTER DATABASE melting_test_v2 RENAME TO melting_test;
```

Or just update configs to use the existing v2 database names.

## Phase 7: Verification

```bash
# 1. Run linter
ruff check src/melting/

# 2. Run tests
./tests/run_tests.sh

# 3. Start dev server
./scripts/run_dev_server.sh

# 4. Build frontend
cd frontend && npm run build

# 5. Test the app manually
```

## Phase 8: Cleanup

```bash
# Remove any remaining v2 references
grep -r "melting_v2" src/ tests/ scripts/
grep -r "frontend_v2" .
grep -r "tests_v2" .

# Remove this planning file
rm v1_cleanup.md
```

## Files Changed Summary

| Category | Count (approx) |
|----------|----------------|
| Python imports | ~80 files |
| Shell scripts | ~5 files |
| CI/CD configs | ~2 files |
| Test configs | ~3 files |

## Rollback Plan

If something goes wrong:

```bash
# Restore v1 code from archive
cp -r ~/archives/melting-v1/frontend ./frontend_old
cp -r ~/archives/melting-v1/src-melting ./src/melting_old

# Git reset if needed
git checkout -- .
```
