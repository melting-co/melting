#!/usr/bin/env python3
"""
PreToolUse hook: DAOs can only be imported in core/ layer.

Architecture rule: Only managers (in core/) should access DAOs.
Routes, connectors, MCP tools, tasks, infra must use managers.

Exit codes:
- 0: No violations
- 2: Violation found, block edit
"""
import json
import re
import sys


def main():
    input_data = json.load(sys.stdin)

    tool_name = input_data.get('tool_name', '')
    tool_input = input_data.get('tool_input', {})

    if tool_name not in ('Edit', 'Write'):
        sys.exit(0)

    file_path = tool_input.get('file_path', '')

    if not file_path.endswith('.py'):
        sys.exit(0)

    # Only check melting source files
    if '/src/melting/' not in file_path:
        sys.exit(0)

    # DAOs ARE allowed in core/ (that's where managers are)
    if '/core/' in file_path:
        sys.exit(0)

    # Get content being written
    if tool_name == 'Write':
        content = tool_input.get('content', '')
    else:
        content = tool_input.get('new_string', '')

    if not content:
        sys.exit(0)

    # Check for DAO imports
    dao_import_pattern = r'from\s+melting\.core\.dao[.\w]*\s+import|import\s+melting\.core\.dao'
    
    violations = []
    for i, line in enumerate(content.split('\n'), 1):
        if re.search(dao_import_pattern, line):
            violations.append(f"Line {i}: {line.strip()}")

    if violations:
        # Extract which layer is being edited
        layer = "unknown"
        if '/api/' in file_path:
            layer = "API routes"
        elif '/connectors/' in file_path:
            layer = "Connectors"
        elif '/mcp_server/' in file_path:
            layer = "MCP tools"
        elif '/tasks/' in file_path:
            layer = "Tasks"
        elif '/infra/' in file_path:
            layer = "Infrastructure"

        error_msg = (
            f"DAO ACCESS VIOLATION\n"
            f"{layer} cannot import DAOs directly — use managers.\n\n"
            f"Violations:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            f"\nArchitecture: Routes/Connectors/MCP → Managers → DAOs\n"
            f"Fix: Import from melting.core.<name>_manager instead"
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
