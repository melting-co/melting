# Database Backup & Restore

## Overview

Melting.io includes local database backup and restore scripts for PostgreSQL development. These scripts help you:
- Create safe backups before migrations or major changes
- Restore database state if something goes wrong
- Manage backup retention automatically

## Scripts

### `scripts/backup_database.sh`
Creates compressed PostgreSQL backups of the `melting_db` database.

### `scripts/restore_database.sh`
Restores database from a backup file.

## Usage

### Creating Backups

**Automatic timestamp backup:**
```bash
./scripts/backup_database.sh
```
Creates: `backups/melting_db_20251114_225243.sql.gz`

**Named backup (recommended for migrations):**
```bash
./scripts/backup_database.sh before_migration
```
Creates: `backups/melting_db_before_migration.sql.gz`

**Other useful backup names:**
```bash
./scripts/backup_database.sh pre_v0.2.0
./scripts/backup_database.sh before_schema_change
./scripts/backup_database.sh working_state
```

### Restoring Backups

**List available backups:**
```bash
./scripts/restore_database.sh
```

**Restore from backup:**
```bash
./scripts/restore_database.sh backups/melting_db_before_migration.sql.gz
```

## Features

- **Automatic Compression**: Uses gzip to save disk space
- **Auto-Cleanup**: Keeps last 7 backups, removes older ones automatically
- **Clean Restores**: Uses `--clean --if-exists` flags to handle existing tables
- **Environment-Aware**: Reads database credentials from `.env` file
- **Safe Permissions**: Uses `--no-owner --no-privileges` for portability

## Recommended Workflows

### Before Running Migrations

```bash
# 1. Create backup
./scripts/backup_database.sh before_migration

# 2. Run migrations
python scripts/run_migrations.py

# 3. Verify migrations worked
./tests/run_tests.sh

# 4. If something went wrong, restore
./scripts/restore_database.sh backups/melting_db_before_migration.sql.gz
```

### Before Major Schema Changes

```bash
# Backup with descriptive name
./scripts/backup_database.sh before_adding_jobs_table

# Make your changes...
python scripts/run_migrations.py

# If needed, rollback
./scripts/restore_database.sh backups/melting_db_before_adding_jobs_table.sql.gz
```

### Creating a "Golden State" Backup

```bash
# After setting up test data or a known-good state
./scripts/backup_database.sh golden_state

# Later, restore to this state for testing
./scripts/restore_database.sh backups/melting_db_golden_state.sql.gz
```

## Technical Details

### Backup Process

1. Loads environment variables from `.env`
2. Uses `pg_dump` with these flags:
   - `--clean`: Add DROP commands before CREATE
   - `--if-exists`: Use IF EXISTS for DROP commands
   - `--no-owner`: Don't include ownership commands
   - `--no-privileges`: Don't include privilege commands
   - `-F p`: Plain text SQL format
3. Compresses with gzip
4. Cleans up old backups (keeps last 7)

### Restore Process

1. Validates backup file exists
2. Decompresses if `.gz` file
3. Runs SQL file with `psql`
4. Cleans up temporary decompressed file

### Environment Variables Required

From `.env`:
- `DB_HOST` - Database host (default: localhost)
- `DB_PORT` - Database port (default: 5432)
- `DB_NAME` - Database name (melting_db)
- `DB_USER` - Database username (melting)
- `DB_PASSWORD` - Database password

## Storage

Backups are stored in `backups/` directory:
```
backups/
├── melting_db_20251114_153045.sql.gz
├── melting_db_before_migration.sql.gz
├── melting_db_golden_state.sql.gz
└── ...
```

**Note**: The `backups/` directory is NOT in `.gitignore` intentionally, allowing you to commit important backup states if needed.

## Backup Retention

- Automatic cleanup keeps last **7 backups**
- Older backups are removed during each new backup
- Named backups are treated the same as timestamped ones

To keep a backup permanently, move it out of the `backups/` directory:
```bash
cp backups/melting_db_golden_state.sql.gz ~/safe_backups/
```

## Troubleshooting

### "Permission denied" error
```bash
chmod +x scripts/backup_database.sh scripts/restore_database.sh
```

### "command not found: pg_dump"
Install PostgreSQL client tools:
```bash
# macOS
brew install postgresql

# Ubuntu/Debian
sudo apt-get install postgresql-client
```

### "connection refused" error
Check that PostgreSQL is running:
```bash
pg_isready -h localhost -p 5432
```

### Large backup file
If backups are very large (>100MB), consider:
1. Excluding specific tables: Modify script to use `--exclude-table`
2. Data-only backups: Use `--data-only` flag
3. External storage: Move old backups to S3 or external storage

## Best Practices

1. **Always backup before migrations**: Create a backup before running `run_migrations.py`
2. **Use descriptive names**: Named backups are easier to identify than timestamps
3. **Test restores**: Periodically test that backups can be restored successfully
4. **Don't commit large backups**: If `backups/` gets large, don't commit to git
5. **Backup before deployment**: Create a backup of production-like state before deploying

## Production Backups

**Important**: These scripts are designed for **local development only**.

For production, use:
- **AWS RDS**: Automated backups with point-in-time recovery
- **Managed PostgreSQL**: Built-in backup solutions (Render, Heroku, etc.)
- **pg_dump with cron**: Scheduled backups to S3

See deployment documentation for production backup strategies.
