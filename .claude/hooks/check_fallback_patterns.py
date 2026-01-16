#!/usr/bin/env python3
"""
PostToolUse hook: Block anti-patterns that mask errors.

Detects patterns documented in CLAUDE.md:
- dict.get(key, default) - Should use dict[key] to fail fast
- except: pass / except Exception: pass - Should raise SystemOperationException
- isinstance/hasattr with fallback else - Masks type errors

Exit codes:
- 0: No violations found
- 2: Violations found, block with feedback
"""
import ast
import json
import sys

# File path patterns excluded from specific rules
FILE_EXCLUSIONS = {
    "isinstance_hasattr": [
        "response_handler.py",
        "jsonb_utils.py",
        # LangGraph agents - output types vary based on framework internals
        "hunt_agent.py",
        "messaging_agent.py",
    ],
    "dict_get": [
        "gmail_client.py",
        "apollo_client.py",
        "openai_client.py",
        "response_handler.py",
        "auth_config.py",
        "main.py",
        "auth_middleware.py",
        # LangGraph agents - streaming event data has optional fields
        "hunt_agent.py",
        "messaging_agent.py",
        # Response models - parse external API responses with optional fields
        "responses.py",
    ],
}


def is_excluded(file_path: str, rule: str) -> bool:
    """Check if a file is excluded from a specific rule."""
    for excluded in FILE_EXCLUSIONS.get(rule, []):
        if file_path.endswith(excluded):
            return True
    return False


class FallbackPatternVisitor(ast.NodeVisitor):
    """AST visitor to detect fallback anti-patterns."""

    def __init__(self, file_path: str, source_lines: list):
        self.file_path = file_path
        self.source_lines = source_lines
        self.violations = []
        self.skip_isinstance = is_excluded(file_path, "isinstance_hasattr")
        self.skip_dict_get = is_excluded(file_path, "dict_get")

    def _has_noqa(self, lineno: int) -> bool:
        """Check if line has a noqa comment."""
        if lineno < 1 or lineno > len(self.source_lines):
            return False
        line = self.source_lines[lineno - 1]
        return "# noqa" in line

    def visit_Call(self, node):
        """Check for dict.get(key, default) with default values."""
        if self.skip_dict_get:
            self.generic_visit(node)
            return

        if isinstance(node.func, ast.Attribute) and node.func.attr == 'get':
            if len(node.args) >= 2 or any(kw.arg == 'default' for kw in node.keywords):
                has_non_none_default = False

                if len(node.args) >= 2:
                    default_arg = node.args[1]
                    if not (isinstance(default_arg, ast.Constant) and default_arg.value is None):
                        has_non_none_default = True

                for kw in node.keywords:
                    if kw.arg == 'default':
                        if not (isinstance(kw.value, ast.Constant) and kw.value.value is None):
                            has_non_none_default = True

                if has_non_none_default and not self._has_noqa(node.lineno):
                    self.violations.append(
                        f"Line {node.lineno}: dict.get() with default value - "
                        f"use dict[key] to fail fast on missing keys"
                    )

        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        """Check for swallowed exceptions."""
        is_pass_only = (
            len(node.body) == 1 and
            isinstance(node.body[0], ast.Pass)
        )

        is_empty_or_ellipsis = (
            len(node.body) == 1 and
            isinstance(node.body[0], ast.Expr) and
            isinstance(node.body[0].value, ast.Constant) and
            node.body[0].value.value is ...
        )

        if (is_pass_only or is_empty_or_ellipsis) and not self._has_noqa(node.lineno):
            exception_type = "Exception" if node.type is None else ast.unparse(node.type)
            self.violations.append(
                f"Line {node.lineno}: Exception swallowing (except {exception_type}: pass) - "
                f"raise SystemOperationException instead"
            )

        self.generic_visit(node)

    def visit_If(self, node):
        """Check for isinstance/hasattr with fallback else."""
        if self.skip_isinstance:
            self.generic_visit(node)
            return

        if isinstance(node.test, ast.Call):
            if isinstance(node.test.func, ast.Name):
                func_name = node.test.func.id
                if func_name in ('isinstance', 'hasattr') and node.orelse:
                    else_is_simple = (
                        len(node.orelse) == 1 and
                        isinstance(node.orelse[0], ast.Raise)
                    )

                    if not else_is_simple and not self._has_noqa(node.lineno):
                        self.violations.append(
                            f"Line {node.lineno}: {func_name}() with fallback else - "
                            f"masks type errors; expect the correct type or raise"
                        )

        self.generic_visit(node)


def check_content(content: str, file_path: str) -> list:
    """Check content for fallback pattern violations."""
    try:
        source_lines = content.splitlines()
        tree = ast.parse(content)
    except SyntaxError:
        return []

    visitor = FallbackPatternVisitor(file_path, source_lines)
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

    # For Write, check the full content
    # For Edit, we need to check the new_string in context
    if tool_name == 'Write':
        content = tool_input.get('content', '')
    else:
        content = tool_input.get('new_string', '')

    if not content:
        sys.exit(0)

    violations = check_content(content, file_path)

    if violations:
        error_msg = (
            "FALLBACK PATTERN VIOLATION\n"
            "Code contains patterns that mask errors (CLAUDE.md principles).\n\n"
            "Violations found:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            "\nFix: Use fail-fast patterns instead.\n"
            "- dict.get(k, default) -> dict[k]\n"
            "- except: pass -> raise SystemOperationException(..., e)\n"
            "- isinstance with else fallback -> expect correct type"
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
