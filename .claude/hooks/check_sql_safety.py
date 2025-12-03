#!/usr/bin/env python3
"""
PostToolUse hook: Ensure SQL queries in DAOs use parameterized queries.

Detects unsafe patterns:
- f-strings containing SQL keywords: f"SELECT * FROM {table}"
- String concatenation with SQL: "SELECT * FROM " + table
- Format strings with SQL: "WHERE id = '{}'".format(id)

Safe patterns (allowed):
- Parameterized queries: "SELECT * FROM jobs WHERE id = $1"
- Constant SQL strings without interpolation

Exit codes:
- 0: No violations found
- 2: Violations found, block with feedback
"""
import ast
import json
import re
import sys


SQL_KEYWORDS = [
    'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'FROM', 'WHERE',
    'JOIN', 'CREATE', 'DROP', 'ALTER', 'TRUNCATE', 'INTO',
    'VALUES', 'SET', 'ORDER BY', 'GROUP BY', 'HAVING', 'LIMIT',
]

SQL_PATTERN = re.compile(
    r'\b(' + '|'.join(SQL_KEYWORDS) + r')\b',
    re.IGNORECASE
)


def is_dao_file(file_path: str) -> bool:
    """Check if the file is a DAO file."""
    return '/dao/' in file_path or file_path.endswith('_dao.py')


class SQLSafetyVisitor(ast.NodeVisitor):
    """AST visitor to detect unsafe SQL patterns."""

    def __init__(self, source_lines: list):
        self.source_lines = source_lines
        self.violations = []

    def _has_noqa(self, lineno: int) -> bool:
        """Check if line has a noqa comment."""
        if lineno < 1 or lineno > len(self.source_lines):
            return False
        line = self.source_lines[lineno - 1]
        return "# noqa" in line

    def _is_sql_string(self, s: str) -> bool:
        """Check if a string contains SQL keywords."""
        return bool(SQL_PATTERN.search(s))

    def visit_JoinedStr(self, node):
        """Check f-strings for SQL injection risks."""
        # Reconstruct the f-string to check for SQL
        parts = []
        has_variable = False

        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            elif isinstance(value, ast.FormattedValue):
                has_variable = True
                parts.append("{}")

        full_string = ''.join(parts)

        if has_variable and self._is_sql_string(full_string):
            if not self._has_noqa(node.lineno):
                self.violations.append(
                    f"Line {node.lineno}: f-string with SQL and variables - "
                    f"use parameterized query ($1, $2, ...) instead"
                )

        self.generic_visit(node)

    def visit_BinOp(self, node):
        """Check string concatenation for SQL injection risks."""
        if isinstance(node.op, ast.Add):
            # Check if either side is a string containing SQL
            left_sql = False
            right_sql = False

            if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
                left_sql = self._is_sql_string(node.left.value)
            if isinstance(node.right, ast.Constant) and isinstance(node.right.value, str):
                right_sql = self._is_sql_string(node.right.value)

            # If SQL is being concatenated with a non-constant, flag it
            if left_sql and not isinstance(node.right, ast.Constant):
                if not self._has_noqa(node.lineno):
                    self.violations.append(
                        f"Line {node.lineno}: SQL string concatenation - "
                        f"use parameterized query ($1, $2, ...) instead"
                    )
            elif right_sql and not isinstance(node.left, ast.Constant):
                if not self._has_noqa(node.lineno):
                    self.violations.append(
                        f"Line {node.lineno}: SQL string concatenation - "
                        f"use parameterized query ($1, $2, ...) instead"
                    )

        self.generic_visit(node)

    def visit_Call(self, node):
        """Check for .format() calls on SQL strings."""
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'format':
            if isinstance(node.func.value, ast.Constant):
                if isinstance(node.func.value.value, str):
                    if self._is_sql_string(node.func.value.value):
                        if not self._has_noqa(node.lineno):
                            self.violations.append(
                                f"Line {node.lineno}: SQL string with .format() - "
                                f"use parameterized query ($1, $2, ...) instead"
                            )

        self.generic_visit(node)


def check_content(content: str) -> list:
    """Check content for SQL safety violations."""
    try:
        source_lines = content.splitlines()
        tree = ast.parse(content)
    except SyntaxError:
        return []

    visitor = SQLSafetyVisitor(source_lines)
    visitor.visit(tree)
    return visitor.violations


def main():
    input_data = json.load(sys.stdin)

    tool_name = input_data.get('tool_name', '')
    tool_input = input_data.get('tool_input', {})

    if tool_name not in ('Edit', 'Write'):
        sys.exit(0)

    file_path = tool_input.get('file_path', '')

    if not file_path.endswith('.py'):
        sys.exit(0)

    # Only check DAO files
    if not is_dao_file(file_path):
        sys.exit(0)

    if tool_name == 'Write':
        content = tool_input.get('content', '')
    else:
        content = tool_input.get('new_string', '')

    if not content:
        sys.exit(0)

    violations = check_content(content)

    if violations:
        error_msg = (
            "SQL SAFETY VIOLATION\n"
            "DAO contains SQL injection risks. Use parameterized queries.\n\n"
            "Violations found:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            "\nFix: Use $1, $2, ... placeholders with asyncpg.\n"
            "Example:\n"
            '  UNSAFE: f"SELECT * FROM users WHERE id = \'{user_id}\'"\n'
            '  SAFE:   "SELECT * FROM users WHERE id = $1", user_id'
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
