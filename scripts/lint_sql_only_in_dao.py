#!/usr/bin/env python3
"""Check that SQL queries only appear in DAO files."""
import re
import sys
from pathlib import Path

# SQL patterns that indicate actual queries, not just words
SQL_PATTERNS = [
    re.compile(r'SELECT\s+[\w\*,\s]+\s+FROM\s+', re.IGNORECASE),
    re.compile(r'INSERT\s+INTO\s+', re.IGNORECASE),
    re.compile(r'UPDATE\s+\w+\s+SET\s+', re.IGNORECASE),
    re.compile(r'DELETE\s+FROM\s+', re.IGNORECASE),
    re.compile(r'CREATE\s+TABLE\s+', re.IGNORECASE),
    re.compile(r'DROP\s+TABLE\s+', re.IGNORECASE),
    re.compile(r'ALTER\s+TABLE\s+', re.IGNORECASE),
]

ALLOWED_PATHS = ['core/dao/']
EXCLUDED_PATHS = [
    'scripts/',
    'tests/',
    'alembic/',
    'connectors/',
]


def check_file(filepath: Path) -> list:
    """Check a single file for SQL violations."""
    violations = []
    filepath_str = str(filepath)

    for excluded in EXCLUDED_PATHS:
        if excluded in filepath_str:
            return []

    for allowed in ALLOWED_PATHS:
        if allowed in filepath_str:
            return []

    try:
        source = filepath.read_text()
    except (OSError, UnicodeDecodeError):
        return []

    for i, line in enumerate(source.splitlines(), 1):
        if line.strip().startswith('#'):
            continue
        if '# noqa' in line:
            continue
        for pattern in SQL_PATTERNS:
            if pattern.search(line):
                violations.append(f"{filepath}:{i}: SQL outside DAO - move to core/dao/")
                break

    return violations


def main():
    src_dir = Path('src/melting')

    if not src_dir.exists():
        print(f"Error: {src_dir} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    for pyfile in src_dir.glob('**/*.py'):
        if '__pycache__' in str(pyfile):
            continue
        violations.extend(check_file(pyfile))

    if violations:
        print("SQL Outside DAO Violations Found:")
        print("-" * 40)
        for v in violations[:20]:
            print(v)
        if len(violations) > 20:
            print(f"  ... and {len(violations) - 20} more")
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("No SQL outside DAO violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
