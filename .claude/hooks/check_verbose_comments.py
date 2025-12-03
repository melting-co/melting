#!/usr/bin/env python3
"""
PostToolUse hook: Block verbose comment patterns.

Detects patterns:
- "# This function..." / "# This method..." / "# This class..."
- Docstrings that just restate the function signature

Exit codes:
- 0: No violations found
- 2: Violations found, block with feedback
"""
import ast
import json
import re
import sys


# Patterns for verbose comments
VERBOSE_COMMENT_PATTERNS = [
    (r'#\s*This\s+(function|method|class|module|variable|code)\s',
     "Comment starting with 'This {0}...' - be more direct"),
    (r'#\s*The\s+following\s+(code|function|method|block)\s',
     "Comment starting with 'The following...' - be more direct"),
]


def check_verbose_comments(content: str) -> list:
    """Check for verbose comment patterns."""
    violations = []
    lines = content.splitlines()

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped.startswith('#'):
            continue

        for pattern, msg_template in VERBOSE_COMMENT_PATTERNS:
            match = re.search(pattern, stripped, re.IGNORECASE)
            if match:
                # Extract what was matched for the message
                what = match.group(1) if match.lastindex else ""
                msg = msg_template.format(what)
                violations.append(f"Line {i}: {msg}")
                break

    return violations


def check_redundant_docstrings(content: str) -> list:
    """Check for docstrings that just restate function names."""
    violations = []

    try:
        tree = ast.parse(content)
    except SyntaxError:
        return violations

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # Check if function has a docstring
            if (node.body and
                isinstance(node.body[0], ast.Expr) and
                isinstance(node.body[0].value, ast.Constant) and
                isinstance(node.body[0].value.value, str)):

                docstring = node.body[0].value.value.strip().lower()
                func_name = node.name.lower()

                # Check for redundant patterns
                # E.g., "get_user" -> "get user" or "getuser"
                name_words = re.sub(r'[_-]', ' ', func_name)
                name_no_sep = re.sub(r'[_-]', '', func_name)

                # Docstring is redundant if it's basically just the function name
                is_redundant = False

                # Pattern: "Get user" for function "get_user"
                if docstring == name_words:
                    is_redundant = True
                # Pattern: "Get user." for function "get_user"
                elif docstring.rstrip('.') == name_words:
                    is_redundant = True
                # Pattern: starts with function name words and is very short
                elif (docstring.startswith(name_words) and
                      len(docstring) < len(name_words) + 15):
                    is_redundant = True

                if is_redundant:
                    violations.append(
                        f"Line {node.body[0].lineno}: Redundant docstring "
                        f"restates function name '{node.name}' - "
                        f"add meaningful description or remove"
                    )

    return violations


def main():
    input_data = json.load(sys.stdin)

    tool_name = input_data.get('tool_name', '')
    tool_input = input_data.get('tool_input', {})

    if tool_name not in ('Edit', 'Write'):
        sys.exit(0)

    file_path = tool_input.get('file_path', '')

    if not file_path.endswith('.py'):
        sys.exit(0)

    if tool_name == 'Write':
        content = tool_input.get('content', '')
    else:
        content = tool_input.get('new_string', '')

    if not content:
        sys.exit(0)

    violations = []
    violations.extend(check_verbose_comments(content))
    violations.extend(check_redundant_docstrings(content))

    if violations:
        error_msg = (
            "VERBOSE COMMENT VIOLATION\n"
            "Code contains verbose or redundant comments.\n\n"
            "Violations found:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            "\nFix: Make comments direct and meaningful.\n"
            "- Instead of '# This function gets user' use '# Fetch user from database'\n"
            "- Instead of restating function name, describe WHY or edge cases"
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
