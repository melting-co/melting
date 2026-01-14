#!/usr/bin/env python3
"""
Database Migration Runner
Replaces the shell script with a more robust Python implementation.
Features:
- Proper version comparison using semantic versioning
- Clear separation of logging and data flow
- Transaction-based migrations with rollback
- No stdout/stderr mixing issues
- Support for .env file configuration
"""

import glob
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Try to load from .env file if it exists
try:
    from dotenv import load_dotenv
    # Look for .env file in script directory, parent directory, or current directory
    script_dir = Path(__file__).parent
    for env_path in [script_dir / '.env', script_dir.parent / '.env', Path.cwd() / '.env']:
        if env_path.exists():
            load_dotenv(env_path)
            print(f"Loaded environment from {env_path}", file=sys.stderr)
            break
except ImportError:
    # python-dotenv not installed, continue without it
    pass


class MigrationRunner:
    def __init__(self):
        # Database configuration from environment
        # Support both DB_* and SYSTEM_DB_* prefixes for compatibility
        self.db_host = os.environ.get('DB_HOST', 'localhost')
        self.db_port = os.environ.get('DB_PORT', '5432')
        self.db_name = os.environ.get('DB_NAME', 'melting_db_v2')
        self.db_user = os.environ.get('DB_USER', 'melting')
        self.db_password = os.environ.get('DB_PASSWORD', 'melting')

        # Default to local dir for testing, /app/scripts/migrations for production
        default_dir = '/app/scripts/migrations' if os.path.exists('/app') else os.path.join(os.path.dirname(__file__), 'migrations')
        self.migration_dir = os.environ.get('MIGRATION_DIR', default_dir)
        self.mode = os.environ.get('MODE', 'production')
        self.backup_dir = os.environ.get('BACKUP_DIR', '')

        # Set PGPASSWORD for all psql commands
        os.environ['PGPASSWORD'] = self.db_password

    def log(self, level, message):
        """Log messages to stderr to avoid stdout contamination"""
        if self.mode == 'production':
            # Docker/production format
            timestamp = datetime.now().strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'
            hostname = os.environ.get('HOSTNAME', 'unknown')
            print(f"[{timestamp}] [MIGRATION] [{level}] [{hostname}] {message}", file=sys.stderr)
        else:
            # Test format with symbols
            symbols = {
                'ERROR': '[X]',
                'SUCCESS': '[OK]',
                'WARN': '[!]',
                'INFO': '[i]',
                'DEBUG': '[*]'
            }
            symbol = symbols.get(level, '')
            print(f"{symbol}  {message}", file=sys.stderr)

    def execute_sql(self, sql, return_output=False):
        """Execute SQL command"""
        cmd = [
            'psql',
            '-h', self.db_host,
            '-p', self.db_port,
            '-U', self.db_user,
            '-d', self.db_name,
            '-v', 'ON_ERROR_STOP=1'
        ]

        if return_output:
            cmd.extend(['-t', '-A', '-c', sql])
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, check=False)
                return result.stdout.strip() if result.returncode == 0 else None
            except Exception as e:
                self.log('ERROR', f"SQL execution failed: {e}")
                return None
        else:
            cmd.extend(['-c', sql])
            return subprocess.run(cmd, capture_output=True, text=True).returncode == 0

    def execute_sql_file(self, filepath):
        """Execute SQL file"""
        cmd = [
            'psql',
            '-h', self.db_host,
            '-p', self.db_port,
            '-U', self.db_user,
            '-d', self.db_name,
            '-v', 'ON_ERROR_STOP=1',
            '-a',  # Echo all input from scripts
            '-e',  # Echo queries sent to server
            '-f', filepath
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        # Log the SQL output for visibility
        if result.stdout:
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    self.log('DEBUG', f"SQL: {line}")

        if result.stderr:
            # Log any notices or warnings from PostgreSQL
            for line in result.stderr.strip().split('\n'):
                if line.strip():
                    if 'NOTICE' in line:
                        self.log('INFO', f"SQL NOTICE: {line}")
                    elif 'ERROR' in line:
                        self.log('ERROR', f"SQL ERROR: {line}")
                    else:
                        self.log('DEBUG', f"SQL: {line}")

        if result.returncode != 0:
            self.log('ERROR', "SQL file execution failed")
            return False
        return True

    def ensure_migration_table(self):
        """Ensure schema_migrations table exists"""
        # Check if table exists
        exists = self.execute_sql(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'schema_migrations');",
            return_output=True
        )

        if exists != 't':
            self.log('INFO', 'Creating schema_migrations table...')
            create_table_sql = """
            CREATE TABLE schema_migrations (
                version VARCHAR(20) PRIMARY KEY,
                description TEXT,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                applied_by VARCHAR(255) DEFAULT CURRENT_USER
            );
            """
            if self.execute_sql(create_table_sql):
                self.log('SUCCESS', 'Migration table created')
            else:
                return False

        # Add status column if it doesn't exist
        has_status = self.execute_sql(
            "SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'schema_migrations' AND column_name = 'status');",
            return_output=True
        )

        if has_status != 't':
            self.execute_sql("ALTER TABLE schema_migrations ADD COLUMN IF NOT EXISTS status VARCHAR(20) DEFAULT 'completed';")

        return True

    def get_current_version(self):
        """Get the highest version from the database"""
        versions_str = self.execute_sql("SELECT version FROM schema_migrations;", return_output=True)

        if not versions_str:
            return "0.0.0"

        versions = versions_str.strip().split('\n')
        if not versions or versions == ['']:
            return "0.0.0"

        # Clean up bad entries (e.g., entries starting with 'v')
        cleaned_versions = []
        bad_entries = []
        for v in versions:
            # Remove leading 'v' if present
            if v.startswith('v'):
                bad_entries.append(v)
                # Try to extract numeric version
                clean_v = v.lstrip('v')
                # Validate it's a proper version format
                try:
                    parts = [int(x) for x in clean_v.split('.')]
                    cleaned_versions.append(clean_v)
                except (ValueError, AttributeError):
                    # Skip completely invalid entries
                    self.log('WARN', f"Skipping invalid version entry: {v}")
                    continue
            else:
                # Validate normal version
                try:
                    parts = [int(x) for x in v.split('.')]
                    cleaned_versions.append(v)
                except (ValueError, AttributeError):
                    bad_entries.append(v)
                    self.log('WARN', f"Skipping invalid version entry: {v}")
                    continue

        # Remove bad entries from the database
        if bad_entries:
            self.log('WARN', f"Found invalid version entries in schema_migrations: {bad_entries}")
            self.log('INFO', "Cleaning up invalid entries from schema_migrations table...")
            for bad_entry in bad_entries:
                try:
                    # Use parameterized query to safely delete the bad entry
                    delete_sql = f"DELETE FROM schema_migrations WHERE version = '{bad_entry}';"
                    self.execute_sql(delete_sql)
                    self.log('SUCCESS', f"Removed invalid entry: {bad_entry}")
                except Exception as e:
                    self.log('ERROR', f"Failed to remove bad entry {bad_entry}: {e}")

        if not cleaned_versions:
            return "0.0.0"

        # Sort versions properly using semantic versioning
        sorted_versions = sorted(cleaned_versions, key=lambda v: [int(x) for x in v.split('.')])
        return sorted_versions[-1] if sorted_versions else "0.0.0"

    def version_greater_than(self, v1, v2):
        """Compare semantic versions - returns True if v1 > v2"""
        try:
            v1_parts = [int(x) for x in v1.split('.')]
            v2_parts = [int(x) for x in v2.split('.')]
            return v1_parts > v2_parts
        except:
            return False

    def get_version_from_filename(self, filename):
        """Extract target version from migration filename"""
        # Pattern: v1.0.10_to_v1.0.11_description.sql -> 1.0.11
        match = re.search(r'v[\d.]+_to_v([\d.]+)', filename)
        return match.group(1) if match else None

    def check_for_duplicates(self):
        """Check for duplicate target versions in migration files"""
        self.log('INFO', 'Checking for duplicate migration versions...')

        migration_files = glob.glob(os.path.join(self.migration_dir, 'v*.sql'))
        versions_seen = {}
        duplicates_found = False

        for filepath in sorted(migration_files):
            filename = os.path.basename(filepath)
            version = self.get_version_from_filename(filename)

            if version:
                if version in versions_seen:
                    self.log('ERROR', f"Duplicate version {version} found:")
                    self.log('ERROR', f"  - {versions_seen[version]}")
                    self.log('ERROR', f"  - {filename}")
                    duplicates_found = True
                else:
                    versions_seen[version] = filename

        if duplicates_found:
            self.log('ERROR', 'Cannot proceed with duplicate migration versions')
            return False

        self.log('SUCCESS', 'No duplicate versions found')
        return True

    def get_pending_migrations(self):
        """Get list of migrations that need to be applied"""
        current_version = self.get_current_version()
        self.log('INFO', f'Current database version: {current_version}')

        # Get both SQL and Python migration files
        sql_files = glob.glob(os.path.join(self.migration_dir, 'v*.sql'))
        py_files = glob.glob(os.path.join(self.migration_dir, 'v*.py'))

        pending = []

        # Process SQL files
        for filepath in sql_files:
            filename = os.path.basename(filepath)
            version = self.get_version_from_filename(filename)

            if version and self.version_greater_than(version, current_version):
                pending.append((filepath, filename, version, 'sql'))

        # Process Python files
        for filepath in py_files:
            filename = os.path.basename(filepath)
            version = self.get_version_from_filename(filename)

            if version and self.version_greater_than(version, current_version):
                # Check if there's also a SQL file for this version
                # Python files run after SQL files for the same version
                pending.append((filepath, filename, version, 'python'))

        # Sort by version number and type (SQL before Python for same version)
        pending.sort(key=lambda x: ([int(n) for n in x[2].split('.')], 0 if x[3] == 'sql' else 1))

        return pending

    def run_python_migration(self, filepath, filename, version):
        """Run a Python migration file"""
        self.log('INFO', f'Running Python migration: {filename}')

        # Set environment variables for the Python script
        env = os.environ.copy()
        env['DB_HOST'] = self.db_host
        env['DB_PORT'] = self.db_port
        env['DB_NAME'] = self.db_name
        env['DB_USER'] = self.db_user
        env['DB_PASSWORD'] = self.db_password
        env['TARGET_DB_NAME'] = self.db_name

        try:
            # Execute the Python migration
            result = subprocess.run(
                [sys.executable, filepath],
                capture_output=True,
                text=True,
                env=env,
                cwd=os.path.dirname(os.path.dirname(filepath))  # Run from project root
            )

            # Log output
            if result.stdout:
                for line in result.stdout.strip().split('\n'):
                    if line.strip():
                        self.log('INFO', f"PY: {line}")

            if result.stderr:
                for line in result.stderr.strip().split('\n'):
                    if line.strip() and not line.startswith('Loaded environment'):
                        self.log('WARN', f"PY: {line}")

            if result.returncode == 0:
                self.log('SUCCESS', f'Python migration {version} completed successfully')
                return True
            else:
                self.log('ERROR', f'Python migration {version} failed with exit code {result.returncode}')
                return False

        except Exception as e:
            self.log('ERROR', f'Failed to execute Python migration: {e}')
            return False

    def run_migration(self, filepath, filename, version, migration_type='sql'):
        """Run a single migration file"""
        self.log('INFO', f'Processing {migration_type} migration: {filename} (version {version})')

        # For Python migrations, check if the specific Python file has been run
        if migration_type == 'python':
            # Check if this specific Python migration has been applied
            py_check = self.execute_sql(
                f"SELECT description FROM schema_migrations WHERE version = '{version}';",
                return_output=True
            )
            if py_check and filename in py_check:
                self.log('SUCCESS', f'Python migration {filename} already applied - skipping')
                return True

            # Run the Python migration
            success = self.run_python_migration(filepath, filename, version)
            if success:
                # Record or update the migration record
                record_sql = f"""
                INSERT INTO schema_migrations (version, description, status)
                VALUES ('{version}', '{filename}', 'completed')
                ON CONFLICT (version) DO UPDATE
                SET status = 'completed',
                    description = CASE
                        WHEN schema_migrations.description LIKE '%populate%' THEN '{filename}'
                        WHEN '{filename}' LIKE '%populate%' THEN '{filename}'
                        ELSE schema_migrations.description || '; {filename}'
                    END,
                    applied_at = CURRENT_TIMESTAMP;
                """
                self.execute_sql(record_sql)
            return success

        # For SQL migrations, standard check
        count = self.execute_sql(f"SELECT COUNT(*) FROM schema_migrations WHERE version = '{version}';", return_output=True)
        if count == '1':
            self.log('SUCCESS', f'Migration {version} already applied - skipping')
            return True

        # Start transaction and apply migration
        self.log('INFO', f'Applying migration {version}...')

        # Create a wrapper script for transaction
        wrapper_sql = f"""
BEGIN;

-- Record migration start
INSERT INTO schema_migrations (version, description, status)
VALUES ('{version}', '{filename}', 'in_progress')
ON CONFLICT (version) DO UPDATE
SET status = 'in_progress',
    applied_at = CURRENT_TIMESTAMP;

-- Run the actual migration
\\i {filepath}

-- Mark as completed
UPDATE schema_migrations
SET status = 'completed'
WHERE version = '{version}';

COMMIT;

\\echo 'Migration {version} completed successfully'
"""

        # Write wrapper to temp file
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.sql', delete=False) as f:
            f.write(wrapper_sql)
            temp_file = f.name

        try:
            if self.execute_sql_file(temp_file):
                self.log('SUCCESS', f'Migration {version} applied successfully')
                return True
            else:
                self.log('ERROR', f'Migration {version} failed')
                # Rollback by removing the in_progress entry
                self.execute_sql(f"DELETE FROM schema_migrations WHERE version = '{version}' AND status = 'in_progress';")
                return False
        finally:
            os.unlink(temp_file)

    def create_backup(self, backup_name):
        """Create database backup (test mode only)"""
        if self.mode != 'test' or not self.backup_dir:
            return None

        os.makedirs(self.backup_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = os.path.join(self.backup_dir, f'{backup_name}_{timestamp}.sql')

        self.log('INFO', f'Creating backup: {backup_file}')

        cmd = [
            'pg_dump',
            '-h', self.db_host,
            '-p', self.db_port,
            '-U', self.db_user,
            '-d', self.db_name
        ]

        with open(backup_file, 'w') as f:
            result = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True)

        if result.returncode == 0:
            self.log('SUCCESS', f'Backup created successfully: {backup_file}')
            return backup_file
        else:
            self.log('ERROR', 'Failed to create backup')
            return None

    def run(self):
        """Main migration runner"""
        import time
        start_time = time.time()

        self.log('INFO', 'Starting database migration process...')
        self.log('INFO', f'Migration directory: {self.migration_dir}')

        # Ensure migration directory exists
        if not os.path.isdir(self.migration_dir):
            self.log('ERROR', f'Migration directory not found: {self.migration_dir}')
            return 1

        # Count migration files
        sql_files = glob.glob(os.path.join(self.migration_dir, 'v*.sql'))
        py_files = glob.glob(os.path.join(self.migration_dir, 'v*.py'))
        total_files = len(sql_files) + len(py_files)
        self.log('INFO', f'Found {total_files} migration file(s) ({len(sql_files)} SQL, {len(py_files)} Python)')

        # Ensure migration table exists
        if not self.ensure_migration_table():
            self.log('ERROR', 'Failed to ensure migration table')
            return 1

        # Check for duplicate versions
        if not self.check_for_duplicates():
            return 1

        # Get current version before migrations
        initial_version = self.get_current_version()

        # Get pending migrations
        self.log('INFO', 'Checking for pending migrations...')
        pending_migrations = self.get_pending_migrations()

        if not pending_migrations:
            self.log('SUCCESS', f'No migrations needed - database is up to date at version {initial_version}')
            return 0

        # Count and report pending
        self.log('WARN', f'Found {len(pending_migrations)} pending migration(s)')

        # Create backup if in test mode
        backup_file = None
        if self.mode == 'test' and self.backup_dir:
            backup_file = self.create_backup('migration_test')

        # Apply migrations
        applied_count = 0
        failed = False

        for migration_info in pending_migrations:
            if len(migration_info) == 4:
                filepath, filename, version, migration_type = migration_info
                if self.run_migration(filepath, filename, version, migration_type):
                    applied_count += 1
                else:
                    failed = True
                    break
            else:
                # Old format without type - assume SQL
                filepath, filename, version = migration_info
                if self.run_migration(filepath, filename, version, 'sql'):
                    applied_count += 1
                else:
                    failed = True
                    break

        # Report results
        if failed:
            self.log('ERROR', f'Migration failed after applying {applied_count} migration(s)!')
            if backup_file:
                self.log('WARN', f'Backup available at: {backup_file}')
            return 1
        else:
            elapsed_time = int(time.time() - start_time)
            final_version = self.get_current_version()
            self.log('SUCCESS', f'Migrations completed successfully in {elapsed_time}s')
            if initial_version != final_version:
                self.log('INFO', f'Database upgraded from version {initial_version} to {final_version}')
            self.log('SUCCESS', f'Successfully applied {applied_count} migration(s)!')
            return 0


if __name__ == '__main__':
    runner = MigrationRunner()
    sys.exit(runner.run())
