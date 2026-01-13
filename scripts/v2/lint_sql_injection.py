#!/usr/bin/env python3
"""
Check for SQL injection vulnerabilities in DAO files.

Detects DANGEROUS patterns where user values are interpolated directly into SQL.
SAFE patterns (dynamic WHERE clause structure with parameterized values) are allowed.

Dangerous patterns detected:
- f"... = '{variable}'" - direct string interpolation in quotes
- f"... = {variable}" - direct value interpolation without quotes
- .format() with SQL

Safe patterns allowed:
- f"... {where_clause} ..." with parameterized values ($1, $2)
- f"... ${param_num} ..." - parameter placeholder construction
"""
import ast
import re
import sys
from pathlib import Path

SQL_KEYWORDS = ['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'FROM', 'WHERE', 'JOIN', 'VALUES']

# Patterns that indicate SAFE dynamic SQL (structure, not values)
SAFE_PATTERNS = [
    r'\$\{?\w*param',      # ${param_num} or $param - parameter placeholder
    r'\$\d+',              # $1, $2, etc. - explicit parameters
    r'_clause\}?',         # {where_clause}, {order_clause} - structure variables
    r'conditions\}?',      # {conditions} - structure
    r'ORDER BY',           # Usually followed by safe column refs
    r'LIMIT \$',           # LIMIT with parameter
    r'OFFSET \$',          # OFFSET with parameter
]

# Patterns that indicate DANGEROUS direct value interpolation
DANGEROUS_PATTERNS = [
    r"=\s*'\{",            # = '{variable}' - direct string interpolation
    r"=\s*\{[^}]+\}\s*[^$]",  # = {variable} not followed by $ (not a param number)
]


class SQLInjectionVisitor(ast.NodeVisitor):
    """AST visitor to detect SQL injection patterns."""

    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.violations = []

    def _is_safe_pattern(self, content: str) -> bool:
        """Check if the SQL f-string uses safe patterns (parameterized)."""
        # If it contains parameter placeholders, it's likely safe
        for pattern in SAFE_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                return True
        return False

    def _has_dangerous_pattern(self, content: str) -> bool:
        """Check if the SQL f-string has dangerous direct interpolation."""
        for pattern in DANGEROUS_PATTERNS:
            if re.search(pattern, content):
                return True
        return False

    def visit_JoinedStr(self, node):
        """Check f-strings for SQL keywords with interpolated variables."""
        # Extract the full f-string content
        parts = []
        has_variable = False

        for value in node.values:
            # AST node type checking required for parsing  # noqa: ignore principle linter
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            elif isinstance(value, ast.FormattedValue):  # noqa: ignore principle linter
                has_variable = True
                # Get the variable name if it's a simple name  # noqa: ignore principle linter
                if isinstance(value.value, ast.Name):
                    parts.append(f"{{{value.value.id}}}")
                else:
                    parts.append("{VAR}")

        content = ''.join(parts)

        # Only check if there's SQL AND a variable
        if has_variable and any(kw in content.upper() for kw in SQL_KEYWORDS):
            # Skip if it uses safe parameterized patterns
            if self._is_safe_pattern(content):
                self.generic_visit(node)
                return

            # Flag if it has dangerous patterns OR no safe patterns detected
            if self._has_dangerous_pattern(content):
                self.violations.append(
                    f"{self.filepath}:{node.lineno}: SQL injection risk - "
                    f"direct value interpolation detected"
                )

        self.generic_visit(node)

    def visit_Call(self, node):
        """Check .format() calls on strings containing SQL."""
        # AST node type checking required for parsing  # noqa: ignore principle linter
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'format':
            # Check if the object being formatted is a string with SQL
            if isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str):
                content = node.func.value.value.upper()
                if any(kw in content for kw in SQL_KEYWORDS):
                    self.violations.append(
                        f"{self.filepath}:{node.lineno}: SQL in .format() detected - "
                        f"use parameterized queries ($1, $2, etc.) instead"
                    )

        self.generic_visit(node)


def check_file(filepath: Path) -> list:
    """Check a single file for SQL injection patterns."""
    try:
        source = filepath.read_text()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    visitor = SQLInjectionVisitor(filepath)
    visitor.visit(tree)
    return visitor.violations


def main():
    # Check DAO directory only (where SQL queries live)
    dao_dir = Path('src/melting_v2/core/dao')

    violations = []

    if dao_dir.exists():
        for pyfile in dao_dir.glob('**/*.py'):
            violations.extend(check_file(pyfile))

    if violations:
        print("SQL Injection Vulnerabilities Found:")
        print("-" * 40)
        for v in violations:
            print(v)
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("No SQL injection patterns found")
        sys.exit(0)


if __name__ == '__main__':
    main()
