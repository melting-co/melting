#!/bin/bash
# =============================================================================
# Melting.io Data Migration Script
# =============================================================================
# One-time migration of existing data from local database to Cloud SQL.
#
# Prerequisites:
#   - Cloud SQL Proxy installed: https://cloud.google.com/sql/docs/postgres/sql-proxy
#   - Local PostgreSQL database running with data
#   - GCP infrastructure already set up (run gcp-setup.sh first)
#
# Usage:
#   ./scripts/migrate-data-to-prod.sh
#
# What this script does:
#   1. Exports companies, contacts, jobs tables from local database
#   2. Starts Cloud SQL Proxy (or uses existing connection)
#   3. Imports data to Cloud SQL production database
# =============================================================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

print_color() {
    echo -e "${1}${2}${NC}"
}

print_step() {
    echo ""
    print_color $BLUE "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    print_color $BLUE "  $1"
    print_color $BLUE "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
}

# =============================================================================
# Configuration
# =============================================================================

# Local database settings (from .env or defaults)
LOCAL_DB_HOST="${DB_HOST:-localhost}"
LOCAL_DB_PORT="${DB_PORT:-5432}"
LOCAL_DB_NAME="${DB_NAME:-melting_db}"
LOCAL_DB_USER="${DB_USER:-melting}"

# Cloud SQL settings
CLOUD_SQL_PROXY_PORT="${CLOUD_SQL_PROXY_PORT:-5433}"

# Tables to migrate (in order for foreign key dependencies)
TABLES=("companies" "contacts" "jobs")

# Export file
EXPORT_FILE="data_export_$(date +%Y%m%d_%H%M%S).sql"

print_color $GREEN "Configuration:"
print_color $GREEN "  Local DB: $LOCAL_DB_USER@$LOCAL_DB_HOST:$LOCAL_DB_PORT/$LOCAL_DB_NAME"
print_color $GREEN "  Cloud SQL Proxy Port: $CLOUD_SQL_PROXY_PORT"
print_color $GREEN "  Tables to migrate: ${TABLES[*]}"

# =============================================================================
# Step 1: Verify Local Database Connection
# =============================================================================
print_step "Step 1: Verifying local database connection..."

if ! PGPASSWORD=$DB_PASSWORD psql -h $LOCAL_DB_HOST -p $LOCAL_DB_PORT -U $LOCAL_DB_USER -d $LOCAL_DB_NAME -c "SELECT 1" &>/dev/null; then
    print_color $RED "  ❌ Cannot connect to local database"
    print_color $YELLOW "  Make sure your local PostgreSQL is running and .env is configured"
    exit 1
fi

# Get row counts
print_color $GREEN "  ✅ Connected to local database"
print_color $YELLOW "  Current row counts:"
for table in "${TABLES[@]}"; do
    count=$(PGPASSWORD=$DB_PASSWORD psql -h $LOCAL_DB_HOST -p $LOCAL_DB_PORT -U $LOCAL_DB_USER -d $LOCAL_DB_NAME -t -c "SELECT COUNT(*) FROM $table" 2>/dev/null | tr -d ' ')
    print_color $YELLOW "    $table: $count rows"
done

# =============================================================================
# Step 2: Export Data from Local Database
# =============================================================================
print_step "Step 2: Exporting data from local database..."

# Build the pg_dump command with all tables
TABLE_ARGS=""
for table in "${TABLES[@]}"; do
    TABLE_ARGS="$TABLE_ARGS --table=$table"
done

print_color $YELLOW "  Exporting to $EXPORT_FILE..."

PGPASSWORD=$DB_PASSWORD pg_dump \
    -h $LOCAL_DB_HOST \
    -p $LOCAL_DB_PORT \
    -U $LOCAL_DB_USER \
    -d $LOCAL_DB_NAME \
    --data-only \
    --disable-triggers \
    --no-owner \
    --no-privileges \
    $TABLE_ARGS \
    > $EXPORT_FILE

EXPORT_SIZE=$(du -h $EXPORT_FILE | cut -f1)
print_color $GREEN "  ✅ Export complete: $EXPORT_FILE ($EXPORT_SIZE)"

# =============================================================================
# Step 3: Verify Cloud SQL Proxy Connection
# =============================================================================
print_step "Step 3: Verifying Cloud SQL Proxy connection..."

print_color $YELLOW "  Checking if Cloud SQL Proxy is running on port $CLOUD_SQL_PROXY_PORT..."

if ! nc -z localhost $CLOUD_SQL_PROXY_PORT 2>/dev/null; then
    print_color $RED "  ❌ Cloud SQL Proxy not running on port $CLOUD_SQL_PROXY_PORT"
    echo ""
    print_color $YELLOW "  Please start Cloud SQL Proxy in another terminal:"
    print_color $YELLOW "  cloud-sql-proxy PROJECT_ID:REGION:INSTANCE_NAME --port=$CLOUD_SQL_PROXY_PORT"
    echo ""
    print_color $YELLOW "  Or if you have the connection string:"
    print_color $YELLOW "  cloud-sql-proxy YOUR_CONNECTION_STRING --port=$CLOUD_SQL_PROXY_PORT"
    echo ""
    read -p "Press Enter once Cloud SQL Proxy is running, or Ctrl+C to cancel..."

    # Re-check
    if ! nc -z localhost $CLOUD_SQL_PROXY_PORT 2>/dev/null; then
        print_color $RED "  ❌ Still cannot connect. Exiting."
        exit 1
    fi
fi

print_color $GREEN "  ✅ Cloud SQL Proxy is running"

# =============================================================================
# Step 4: Get Production Database Credentials
# =============================================================================
print_step "Step 4: Getting production database credentials..."

# Try to get from Secret Manager if gcloud is available
if command -v gcloud &>/dev/null; then
    PROD_DB_PASSWORD=$(gcloud secrets versions access latest --secret=DB_PASSWORD 2>/dev/null || echo "")
    PROD_DB_USER=$(gcloud secrets versions access latest --secret=DB_USER 2>/dev/null || echo "postgres")
    PROD_DB_NAME=$(gcloud secrets versions access latest --secret=DB_NAME 2>/dev/null || echo "melting_db")
fi

# Prompt if not available
if [ -z "$PROD_DB_PASSWORD" ]; then
    print_color $YELLOW "  Could not retrieve password from Secret Manager"
    read -sp "  Enter production database password: " PROD_DB_PASSWORD
    echo ""
fi

PROD_DB_USER="${PROD_DB_USER:-postgres}"
PROD_DB_NAME="${PROD_DB_NAME:-melting_db}"

print_color $GREEN "  Production DB: $PROD_DB_USER@localhost:$CLOUD_SQL_PROXY_PORT/$PROD_DB_NAME"

# =============================================================================
# Step 5: Verify Production Database Connection
# =============================================================================
print_step "Step 5: Verifying production database connection..."

if ! PGPASSWORD=$PROD_DB_PASSWORD psql -h localhost -p $CLOUD_SQL_PROXY_PORT -U $PROD_DB_USER -d $PROD_DB_NAME -c "SELECT 1" &>/dev/null; then
    print_color $RED "  ❌ Cannot connect to production database"
    print_color $YELLOW "  Check your credentials and Cloud SQL Proxy"
    exit 1
fi

print_color $GREEN "  ✅ Connected to production database"

# Check if tables exist
print_color $YELLOW "  Checking if schema exists..."
TABLE_EXISTS=$(PGPASSWORD=$PROD_DB_PASSWORD psql -h localhost -p $CLOUD_SQL_PROXY_PORT -U $PROD_DB_USER -d $PROD_DB_NAME -t -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = 'companies'" | tr -d ' ')

if [ "$TABLE_EXISTS" -eq "0" ]; then
    print_color $RED "  ❌ Schema not found. Run create_database.sql first:"
    print_color $YELLOW "  PGPASSWORD=\$PROD_DB_PASSWORD psql -h localhost -p $CLOUD_SQL_PROXY_PORT -U $PROD_DB_USER -d $PROD_DB_NAME < scripts/create_database.sql"
    exit 1
fi

print_color $GREEN "  ✅ Schema exists"

# Show current production row counts
print_color $YELLOW "  Current production row counts:"
for table in "${TABLES[@]}"; do
    count=$(PGPASSWORD=$PROD_DB_PASSWORD psql -h localhost -p $CLOUD_SQL_PROXY_PORT -U $PROD_DB_USER -d $PROD_DB_NAME -t -c "SELECT COUNT(*) FROM $table" 2>/dev/null | tr -d ' ')
    print_color $YELLOW "    $table: $count rows"
done

# =============================================================================
# Step 6: Confirm Migration
# =============================================================================
print_step "Step 6: Confirm Migration"

print_color $YELLOW "  ⚠️  This will INSERT data into the production database."
print_color $YELLOW "  ⚠️  Existing data will NOT be deleted, but duplicates may cause errors."
echo ""
read -p "  Continue with migration? (yes/no): " CONFIRM

if [ "$CONFIRM" != "yes" ]; then
    print_color $RED "  Migration cancelled."
    rm -f $EXPORT_FILE
    exit 0
fi

# =============================================================================
# Step 7: Import Data to Production
# =============================================================================
print_step "Step 7: Importing data to production..."

print_color $YELLOW "  Importing $EXPORT_FILE..."

PGPASSWORD=$PROD_DB_PASSWORD psql \
    -h localhost \
    -p $CLOUD_SQL_PROXY_PORT \
    -U $PROD_DB_USER \
    -d $PROD_DB_NAME \
    -f $EXPORT_FILE

print_color $GREEN "  ✅ Import complete"

# =============================================================================
# Step 8: Verify Migration
# =============================================================================
print_step "Step 8: Verifying migration..."

print_color $YELLOW "  Production row counts after migration:"
ALL_GOOD=true
for table in "${TABLES[@]}"; do
    count=$(PGPASSWORD=$PROD_DB_PASSWORD psql -h localhost -p $CLOUD_SQL_PROXY_PORT -U $PROD_DB_USER -d $PROD_DB_NAME -t -c "SELECT COUNT(*) FROM $table" 2>/dev/null | tr -d ' ')
    print_color $GREEN "    $table: $count rows"
    if [ "$count" -eq "0" ]; then
        ALL_GOOD=false
    fi
done

if [ "$ALL_GOOD" = true ]; then
    print_color $GREEN "  ✅ Migration verified successfully"
else
    print_color $YELLOW "  ⚠️  Some tables have 0 rows - verify this is expected"
fi

# =============================================================================
# Cleanup
# =============================================================================
print_step "Cleanup"

read -p "  Delete export file $EXPORT_FILE? (yes/no): " DELETE_EXPORT
if [ "$DELETE_EXPORT" == "yes" ]; then
    rm -f $EXPORT_FILE
    print_color $GREEN "  ✅ Export file deleted"
else
    print_color $YELLOW "  Export file kept at: $EXPORT_FILE"
fi

# =============================================================================
# Summary
# =============================================================================
print_step "Migration Complete!"

print_color $GREEN "  Data has been migrated from local to production."
print_color $GREEN "  Tables migrated: ${TABLES[*]}"
echo ""
print_color $BLUE "  Next steps:"
print_color $BLUE "    1. Verify data in production via application"
print_color $BLUE "    2. Test application functionality"
print_color $BLUE "    3. Update DNS for melting.live domain"
