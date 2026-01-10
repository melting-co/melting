#!/bin/bash

# Setup Test Database Script for Melting V2
# Creates and initializes the V2 test database for running tests
# Usage: ./scripts/setup_test_database_v2.sh

set -e  # Exit on error

echo "=== Setting up Melting V2 test database ==="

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

# Test database name (V2 uses separate database)
TEST_DB="melting_test_v2"

# Database connection parameters from environment
DB_HOST="${DB_HOST}"
DB_PORT="${DB_PORT}"
DB_USER="${DB_USER}"
DB_PASSWORD="${DB_PASSWORD}"

# Export password for psql commands
export PGPASSWORD="$DB_PASSWORD"

echo "2. Checking if test database exists..."
if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -tc "SELECT 1 FROM pg_database WHERE datname = '$TEST_DB'" | grep -q 1; then
    echo "   Test database '$TEST_DB' already exists"
    echo "   Dropping existing database to start fresh..."
    # Terminate existing connections to the database first
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "
        SELECT pg_terminate_backend(pg_stat_activity.pid)
        FROM pg_stat_activity
        WHERE pg_stat_activity.datname = '$TEST_DB'
        AND pid <> pg_backend_pid();
    " 2>/dev/null || true
    # Now drop the database
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "DROP DATABASE IF EXISTS $TEST_DB;"
fi

echo "3. Creating test database..."
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "CREATE DATABASE $TEST_DB OWNER $DB_USER;"
echo "   ✓ Database '$TEST_DB' created"

echo "4. Setting database timezone to UTC..."
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$TEST_DB" -c "ALTER DATABASE $TEST_DB SET timezone TO 'UTC';"
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$TEST_DB" -c "SET timezone TO 'UTC';"
echo "   ✓ Timezone set to UTC"

echo "5. Creating database schema from V2 schema file..."
# Run the V2 schema SQL file directly (NOT migrations)
SCHEMA_FILE="$SCRIPT_DIR/create_database_v2.sql"
if [ -f "$SCHEMA_FILE" ]; then
    psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$TEST_DB" -f "$SCHEMA_FILE"
    echo "   ✓ Schema created from create_database_v2.sql"
else
    echo "   ERROR: Schema file not found at $SCHEMA_FILE"
    echo "   Expected: scripts/create_database_v2.sql"
    exit 1
fi

echo "6. Creating test user with admin privileges..."
# Create testuser with admin privileges for E2E tests
# V2 schema uses email as identifier (no username column)
# Password hash is for 'testpass123' (bcrypt)
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$TEST_DB" -c "
INSERT INTO users (email, password_hash, first_name, last_name, is_admin, is_active)
VALUES (
    'test@example.com',
    '\$2b\$12\$.Aw0./Djm6035lWIyc43lOlQ8xYxQ247Uqzb.d.ds8GHr8Rwsyfkq',
    'Test',
    'User',
    true,
    true
) ON CONFLICT (email) DO UPDATE SET is_admin = true;
"
echo "   ✓ Test user 'test@example.com' created with admin privileges"

echo "7. Verifying setup..."
# Check for critical tables (V2 schema)
for table in users companies contacts jobs company_tracking job_tracking contact_tracking sequences outreach_messages outreach_templates schema_version; do
    if psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$TEST_DB" -tc "SELECT 1 FROM information_schema.tables WHERE table_name = '$table'" | grep -q 1; then
        echo "   ✓ Table '$table' exists"
    else
        echo "   ✗ Table '$table' is missing!"
        exit 1
    fi
done

# Count total tables
TABLE_COUNT=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$TEST_DB" -tc "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public';" | tr -d ' ')
echo "   Total tables in $TEST_DB: $TABLE_COUNT"

# Verify schema version
SCHEMA_VERSION=$(psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$TEST_DB" -tc "SELECT version FROM schema_version ORDER BY applied_at DESC LIMIT 1;" | tr -d ' ')
echo "   Schema version: $SCHEMA_VERSION"

echo ""
echo "=== V2 Test database setup complete! ==="
echo "Database: $TEST_DB"
echo "User: $DB_USER"
echo "Host: $DB_HOST:$DB_PORT"
echo "Schema: V2 ($SCHEMA_VERSION)"
echo ""
echo "You can now run V2 tests with: DB_NAME=$TEST_DB ./tests/run_tests.sh --module"
