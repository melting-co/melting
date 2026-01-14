#!/bin/bash
# Restore Melting database from backup
# Usage: ./scripts/restore_database.sh <backup_file>

set -e

if [ -z "$1" ]; then
    echo "Usage: $0 <backup_file>"
    echo "Available backups:"
    ls -lh backups/melting_v2_db_*.sql.gz 2>/dev/null || echo "  No backups found"
    exit 1
fi

BACKUP_FILE="$1"

if [ ! -f "$BACKUP_FILE" ]; then
    echo "Error: Backup file not found: $BACKUP_FILE"
    exit 1
fi

# Load environment variables
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

echo "=== Restoring Melting V2 database from backup ==="
echo "Backup file: $BACKUP_FILE"

# Export password
export PGPASSWORD="$DB_PASSWORD"

# Decompress if needed
if [[ "$BACKUP_FILE" == *.gz ]]; then
    echo "Decompressing backup..."
    gunzip -k "$BACKUP_FILE"
    SQL_FILE="${BACKUP_FILE%.gz}"
else
    SQL_FILE="$BACKUP_FILE"
fi

# Restore database
echo "Restoring database..."
psql \
    -h "$DB_HOST" \
    -p "$DB_PORT" \
    -U "$DB_USER" \
    -d "$DB_NAME" \
    -f "$SQL_FILE"

# Clean up decompressed file if we created it
if [[ "$BACKUP_FILE" == *.gz ]]; then
    rm "$SQL_FILE"
fi

echo "✅ Database restored successfully!"
