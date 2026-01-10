#!/bin/bash

# Setup Development Database Script for Melting V2
# Creates and initializes the V2 dev database for local development
# Usage: ./scripts/setup_dev_database_v2.sh

set -e  # Exit on error

echo "=== Setting up Melting V2 development database ==="

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Load environment variables from .env if it exists
if [ -f .env ]; then
    set -a  # Automatically export all variables
    source .env
    set +a
fi

# Check required environment variables
REQUIRED_VARS=(
    "DB_HOST"
    "DB_PORT"
    "DB_USER"
    "DB_PASSWORD"
)

echo "1. Checking required environment variables..."
for var in "${REQUIRED_VARS[@]}"; do
    if [ -z "${!var}" ]; then
        echo "ERROR: Required environment variable $var is not set"
        echo "Please set the following variables in your .env file or environment:"
        echo "  DB_HOST, DB_PORT, DB_USER, DB_PASSWORD"
        exit 1
    fi
done

# V2 dev database name (separate from V1's melting_db)
DEV_DB="melting_v2_db"

# Database connection parameters from environment
DB_HOST="${DB_HOST}"
DB_PORT="${DB_PORT}"
DB_USER="${DB_USER}"
DB_PASSWORD="${DB_PASSWORD}"

# Export password for psql commands
export PGPASSWORD="$DB_PASSWORD"

echo "2. Checking if dev database exists..."
if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -tc "SELECT 1 FROM pg_database WHERE datname = '$DEV_DB'" | grep -q 1; then
    echo "   Dev database '$DEV_DB' already exists"
    read -p "   Drop and recreate? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "   Dropping existing database..."
        # Terminate existing connections to the database first
        psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "
            SELECT pg_terminate_backend(pg_stat_activity.pid)
            FROM pg_stat_activity
            WHERE pg_stat_activity.datname = '$DEV_DB'
            AND pid <> pg_backend_pid();
        " 2>/dev/null || true
        # Now drop the database
        psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "DROP DATABASE IF EXISTS $DEV_DB;"
    else
        echo "   Keeping existing database. Exiting."
        exit 0
    fi
fi

echo "3. Creating dev database..."
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "CREATE DATABASE $DEV_DB OWNER $DB_USER;"
echo "   Database '$DEV_DB' created"

echo "4. Setting database timezone to UTC..."
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DEV_DB" -c "ALTER DATABASE $DEV_DB SET timezone TO 'UTC';"
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DEV_DB" -c "SET timezone TO 'UTC';"
echo "   Timezone set to UTC"

echo "5. Creating database schema from V2 schema file..."
# Run the V2 schema SQL file
SCHEMA_FILE="$SCRIPT_DIR/create_database_v2.sql"
if [ -f "$SCHEMA_FILE" ]; then
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DEV_DB" -f "$SCHEMA_FILE"
    echo "   Schema created from create_database_v2.sql"
else
    echo "   ERROR: Schema file not found at $SCHEMA_FILE"
    echo "   Expected: scripts/create_database_v2.sql"
    exit 1
fi

echo "6. Verifying setup..."
# Check for critical tables (V2 schema)
for table in users companies contacts jobs company_tracking job_tracking contact_tracking sequences outreach_messages outreach_templates; do
    if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DEV_DB" -tc "SELECT 1 FROM information_schema.tables WHERE table_name = '$table'" | grep -q 1; then
        echo "   Table '$table' exists"
    else
        echo "   Table '$table' is missing!"
        exit 1
    fi
done

# Count total tables
TABLE_COUNT=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DEV_DB" -tc "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';" | tr -d ' ')
echo "   Total tables in $DEV_DB: $TABLE_COUNT"

# Check schema version if table exists
if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DEV_DB" -tc "SELECT 1 FROM information_schema.tables WHERE table_name = 'schema_version'" | grep -q 1; then
    SCHEMA_VERSION=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DEV_DB" -tc "SELECT version FROM schema_version ORDER BY applied_at DESC LIMIT 1;" | tr -d ' ')
    echo "   Schema version: $SCHEMA_VERSION"
fi

echo ""
echo "=== V2 Development database setup complete! ==="
echo "Database: $DEV_DB"
echo "User: $DB_USER"
echo "Host: $DB_HOST:$DB_PORT"
echo ""
echo "IMPORTANT: Update your .env file to use the V2 database:"
echo "  DB_NAME=$DEV_DB"
echo ""
echo "Then start the V2 server with: ./scripts/run_dev_server_v2.sh"
