#!/usr/bin/env python3
"""
PreToolUse hook: Block routes/agents from importing DAOs directly.

Architecture rule: Routes and agents must go through the Manager layer,
never directly accessing DAOs.

Exit codes:
- 0: No violations found, allow the edit
- 2: Violations found, block the edit with feedback
"""
import ast
import json
import re
import sys


# Paths where DAO imports are NOT allowed
RESTRICTED_PATH_PATTERNS = [
    r'api/routes/',
    r'agents/',
]

# Files excluded from DAO check (managers that happen to be in agents/)
EXCLUDED_FILES = [
    'conversation_manager.py',
]


def get_file_path(tool_input: dict) -> str:
    """Extract file path from tool input."""
    return tool_input.get('file_path', '')


def get_new_content(tool_name: str, tool_input: dict) -> str:
    """Extract the new content being added."""
    if tool_name == 'Write':
        return tool_input.get('content', '')
    elif tool_name == 'Edit':
        return tool_input.get('new_string', '')
    return ''


def is_restricted_path(file_path: str) -> bool:
    """Check if the file is in a restricted path."""
    for pattern in RESTRICTED_PATH_PATTERNS:
        if re.search(pattern, file_path):
            return True
    return False


def is_excluded_file(file_path: str) -> bool:
    """Check if the file is excluded from checks."""
    for excluded in EXCLUDED_FILES:
        if file_path.endswith(excluded):
            return True
    return False


def check_for_dao_imports(content: str) -> list:
    """Check content for DAO import patterns."""
    violations = []

    # Pattern 1: from melting.core.dao import ...
    from_import_pattern = r'from\s+melting\.core\.dao[.\w]*\s+import'

    # Pattern 2: import melting.core.dao
    import_pattern = r'import\s+melting\.core\.dao'

    lines = content.split('\n')
    for i, line in enumerate(lines, 1):
        if re.search(from_import_pattern, line):
            violations.append(f"Line {i}: DAO import violation - '{line.strip()}'")
        elif re.search(import_pattern, line):
            violations.append(f"Line {i}: DAO import violation - '{line.strip()}'")

    return violations


def main():
    # Read hook input from stdin
    input_data = json.load(sys.stdin)

    tool_name = input_data.get('tool_name', '')
    tool_input = input_data.get('tool_input', {})

    # Only check Edit and Write tools
    if tool_name not in ('Edit', 'Write'):
        sys.exit(0)

    file_path = get_file_path(tool_input)

    # Only check Python files
    if not file_path.endswith('.py'):
        sys.exit(0)

    # Only check restricted paths
    if not is_restricted_path(file_path):
        sys.exit(0)

    # Skip excluded files
    if is_excluded_file(file_path):
        sys.exit(0)

    # Get the new content being added
    new_content = get_new_content(tool_name, tool_input)

    # Check for DAO import violations
    violations = check_for_dao_imports(new_content)

    if violations:
        # Block the edit with feedback
        error_msg = (
            "DAO ACCESS VIOLATION\n"
            "Routes and agents must use Managers, not DAOs directly.\n\n"
            "Violations found:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            "\nFix: Import the manager instead.\n"
            "Example: from melting.core.job_manager import get_job_manager"
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
