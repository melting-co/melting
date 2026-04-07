#!/bin/bash
# Docker entrypoint script for Melting
# Runs database migrations before starting the application
#
# SAFETY: This script NEVER runs create_database.sql
# It ONLY runs incremental migrations from scripts/migrations/
# If the database doesn't exist, it fails fast to prevent data loss
set -e

# Logging function for Cloud Run visibility
log() {
    local level=$1
    local component=$2
    local message=$3
    echo "[$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)] [$component] [$level] $message"
}

log "INFO" "STARTUP" "Starting Melting V2..."
log "INFO" "STARTUP" "Environment: ${ENVIRONMENT:-production}"

# Function to wait for PostgreSQL
wait_for_postgres() {
    log "INFO" "DB_WAIT" "Waiting for PostgreSQL to be ready..."
    log "INFO" "DB_WAIT" "Target: $DB_HOST:$DB_PORT"

    local start_time=$(date +%s)

    # Maximum 60 attempts (2 minutes with 2-second sleep)
    for attempt in $(seq 1 60); do
        if pg_isready -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" > /dev/null 2>&1; then
            local total_time=$(($(date +%s) - start_time))
            log "SUCCESS" "DB_WAIT" "PostgreSQL is ready! (${attempt} attempts, ${total_time}s)"
            return 0
        fi

        # Log every 10 attempts
        if [ $((attempt % 10)) -eq 0 ]; then
            local elapsed=$(($(date +%s) - start_time))
            log "WARN" "DB_WAIT" "Still waiting... (attempt ${attempt}, ${elapsed}s elapsed)"
        fi

        sleep 2
    done

    log "ERROR" "DB_WAIT" "Timeout waiting for PostgreSQL after 2 minutes"
    exit 1
}

# Function to verify database exists and has data (SAFETY CHECK)
verify_database_exists() {
    log "INFO" "DB_CHECK" "Verifying database exists and is initialized..."

    # Check if database exists
    local db_exists=$(PGPASSWORD=$DB_PASSWORD psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -tc \
        "SELECT 1 FROM pg_database WHERE datname = '$DB_NAME'" 2>&1)

    if ! echo "$db_exists" | grep -q "1"; then
        log "ERROR" "DB_CHECK" "FATAL: Database '$DB_NAME' does not exist!"
        log "ERROR" "DB_CHECK" "This entrypoint does NOT create databases - it only runs migrations."
        log "ERROR" "DB_CHECK" "Please ensure the database exists before deploying."
        exit 1
    fi

    log "SUCCESS" "DB_CHECK" "Database '$DB_NAME' exists"

    # Check if schema_migrations table exists (indicates initialized database)
    local schema_exists=$(PGPASSWORD=$DB_PASSWORD psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tc \
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'schema_migrations'" 2>&1)

    if ! echo "$schema_exists" | grep -q "1"; then
        log "ERROR" "DB_CHECK" "FATAL: Database is not initialized (missing 'schema_migrations' table)!"
        log "ERROR" "DB_CHECK" "This entrypoint does NOT initialize databases - it only runs migrations."
        log "ERROR" "DB_CHECK" "Please run create_database.sql manually for new databases."
        exit 1
    fi

    # Get current schema version
    local version=$(PGPASSWORD=$DB_PASSWORD psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tc \
        "SELECT version FROM schema_migrations ORDER BY applied_at DESC LIMIT 1" 2>/dev/null | tr -d ' ')

    # Count tables for visibility
    local table_count=$(PGPASSWORD=$DB_PASSWORD psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tc \
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'" 2>/dev/null | tr -d ' ')

    log "SUCCESS" "DB_CHECK" "Database initialized: ${table_count} tables, schema version ${version}"
}

# Function to run database migrations
run_migrations() {
    log "INFO" "MIGRATION" "Starting database migration process..."
    log "INFO" "MIGRATION" "Migration directory: /app/scripts/migrations"

    # Check current version before migration
    local current_version=$(PGPASSWORD=$DB_PASSWORD psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tc \
        "SELECT version FROM schema_migrations ORDER BY applied_at DESC LIMIT 1" 2>/dev/null | tr -d ' ')

    if [ -n "$current_version" ] && [ "$current_version" != "" ]; then
        log "INFO" "MIGRATION" "Current database version: $current_version"
    else
        log "INFO" "MIGRATION" "No version found in schema_migrations - will create tracking table"
    fi

    # Count migration files
    local migration_count=$(ls -1 /app/scripts/migrations/v*.sql 2>/dev/null | wc -l || echo "0")
    log "INFO" "MIGRATION" "Found $migration_count migration file(s)"

    # Run the Python migration script
    local start_time=$(date +%s)

    if python /app/scripts/run_migrations.py; then
        local migration_time=$(($(date +%s) - start_time))

        # Check new version after migration
        local new_version=$(PGPASSWORD=$DB_PASSWORD psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -tc \
            "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1" 2>/dev/null | tr -d ' ')

        if [ "$current_version" != "$new_version" ]; then
            log "SUCCESS" "MIGRATION" "Migrations completed in ${migration_time}s"
            log "INFO" "MIGRATION" "Database upgraded from $current_version to $new_version"
        else
            log "SUCCESS" "MIGRATION" "No migrations needed - database is up to date at version $current_version"
        fi
        return 0
    else
        log "ERROR" "MIGRATION" "Migration script failed!"
        log "ERROR" "MIGRATION" "Check logs for details. The app will NOT start."
        return 1
    fi
}

# Main execution
main() {
    log "INFO" "STARTUP" "=== Melting Docker Entrypoint ==="
    log "INFO" "STARTUP" "Command: $@"

    # Database configuration
    log "INFO" "CONFIG" "Database config:"
    log "INFO" "CONFIG" "  Host: $DB_HOST"
    log "INFO" "CONFIG" "  Port: $DB_PORT"
    log "INFO" "CONFIG" "  Database: $DB_NAME"
    log "INFO" "CONFIG" "  User: $DB_USER"

    # Step 1: Wait for database
    log "INFO" "STARTUP" "Step 1/3: Checking database connectivity..."
    wait_for_postgres

    # Step 2: Verify database exists (SAFETY - never create from scratch)
    log "INFO" "STARTUP" "Step 2/3: Verifying database exists..."
    verify_database_exists

    # Step 3: Run migrations
    log "INFO" "STARTUP" "Step 3/3: Running database migrations..."
    if ! run_migrations; then
        log "ERROR" "STARTUP" "Migration failed - cannot continue"
        exit 1
    fi

    # Start application
    log "SUCCESS" "STARTUP" "=== Melting initialization complete ==="
    log "INFO" "STARTUP" "Starting application..."

    exec "$@"
}

# Run main with all arguments
main "$@"
