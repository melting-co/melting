#!/usr/bin/env python3
"""
Check that routes and agent tools don't import DAOs directly.

Architecture rule: Routes and agents must go through the Manager layer,
never directly accessing DAOs.
"""
import ast
import sys
from pathlib import Path

# Paths where DAO imports are NOT allowed
RESTRICTED_PATHS = ['api/routes/', 'agents/']

# Files excluded from DAO check (managers that happen to be in agents/)
EXCLUDED_FILES = [
    'conversation_manager.py',  # This IS a manager, just located in agents/
]


def check_file(filepath: Path) -> list:
    """Check a single file for DAO import violations."""
    violations = []

    try:
        source = filepath.read_text()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.module and 'melting.core.dao' in node.module:
                violations.append(
                    f"{filepath}:{node.lineno}: DAO import violation - "
                    f"routes/agents must use managers, not DAOs directly"
                )
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if 'melting.core.dao' in alias.name:
                    violations.append(
                        f"{filepath}:{node.lineno}: DAO import violation - "
                        f"routes/agents must use managers, not DAOs directly"
                    )

    return violations


def main():
    root = Path('src/melting')

    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    for pattern in RESTRICTED_PATHS:
        search_path = root / pattern.rstrip('/')
        if search_path.exists():
            for pyfile in search_path.glob('**/*.py'):
                if pyfile.name in EXCLUDED_FILES:
                    continue
                violations.extend(check_file(pyfile))

    if violations:
        print("DAO Usage Violations Found:")
        print("-" * 40)
        for v in violations:
            print(v)
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("✓ No DAO usage violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
