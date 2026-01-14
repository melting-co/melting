#!/usr/bin/env python3
"""
Check that routes don't import DAOs directly.

Architecture rule: Routes must go through the Manager layer,
never directly accessing DAOs.
"""
import ast
import sys
from pathlib import Path

# Paths where DAO imports are NOT allowed
RESTRICTED_PATHS = ['api/routes/']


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
        # AST node type checking - must use isinstance for AST parsing  # noqa: ignore principle linter
        if isinstance(node, ast.ImportFrom):
            if node.module and 'melting_v2.core.dao' in node.module:
                violations.append(
                    f"{filepath}:{node.lineno}: DAO import violation - "
                    f"routes must use managers, not DAOs directly"
                )
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if 'melting_v2.core.dao' in alias.name:
                    violations.append(
                        f"{filepath}:{node.lineno}: DAO import violation - "
                        f"routes must use managers, not DAOs directly"
                    )

    return violations


def main():
    root = Path('src/melting_v2')

    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    for pattern in RESTRICTED_PATHS:
        search_path = root / pattern.rstrip('/')
        if search_path.exists():
            for pyfile in search_path.glob('**/*.py'):
                violations.extend(check_file(pyfile))

    if violations:
        print("DAO Usage Violations Found:")
        print("-" * 40)
        for v in violations:
            print(v)
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("No DAO usage violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
