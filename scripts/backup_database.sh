#!/bin/bash
# Backup Melting database
# Usage: ./scripts/backup_database.sh [backup_name]

set -e  # Exit on error

# Load environment variables
if [ -f .env ]; then
    set -a  # Automatically export all variables
    source .env
    set +a
fi

# Backup directory
BACKUP_DIR="backups"
mkdir -p "$BACKUP_DIR"

# Backup name (default: timestamp)
BACKUP_NAME="${1:-$(date +%Y%m%d_%H%M%S)}"
BACKUP_FILE="$BACKUP_DIR/melting_v2_db_${BACKUP_NAME}.sql"

echo "=== Backing up Melting V2 database ==="
echo "Backup file: $BACKUP_FILE"

# Export password for pg_dump
export PGPASSWORD="$DB_PASSWORD"

# Create backup using pg_dump
pg_dump \
    -h "$DB_HOST" \
    -p "$DB_PORT" \
    -U "$DB_USER" \
    -d "$DB_NAME" \
    --clean \
    --if-exists \
    --no-owner \
    --no-privileges \
    -F p \
    -f "$BACKUP_FILE"

# Compress the backup
gzip "$BACKUP_FILE"

echo "✅ Backup created: ${BACKUP_FILE}.gz"
echo "Size: $(du -h ${BACKUP_FILE}.gz | cut -f1)"

# Clean up old backups (keep last 7)
echo "Cleaning up old backups (keeping last 7)..."
ls -t "$BACKUP_DIR"/melting_v2_db_*.sql.gz | tail -n +8 | xargs rm -f 2>/dev/null || true

echo "Done!"
