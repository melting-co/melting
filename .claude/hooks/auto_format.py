#!/usr/bin/env python3
"""
PostToolUse hook: Auto-format Python files and check for error-masking patterns.

Actions:
- Runs ruff format on Python files after Edit/Write
- Detects dict.get(key, default) with non-None defaults (AST)
- Detects isinstance/hasattr with fallback else (AST)
- Detects swallowed exceptions — except: pass, except: ... (AST)
- Detects fallback return values in except blocks — return {}, [], None (AST)
- MCP-aware: skips fallback-return checks in MCP tool code

Exit codes:
- 0: Clean (formatting applied silently if needed)
- 2: Anti-pattern violations found, block with feedback
"""
import ast
import json
import re
import subprocess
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

MCP_INDICATORS = re.compile(
    r'mcp|tool_result|is_error|CallToolResult|McpError|ToolError',
    re.IGNORECASE,
)


def is_excluded(file_path: str, rule: str) -> bool:
    for excluded in FILE_EXCLUSIONS.get(rule, []):  # noqa
        if file_path.endswith(excluded):
            return True
    return False


def run_ruff_format(file_path):
    """Run ruff format on the file. Silently succeeds or fails."""
    try:
        subprocess.run(
            ['ruff', 'format', file_path],
            capture_output=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass  # noqa


class FallbackPatternVisitor(ast.NodeVisitor):
    """AST visitor to detect fallback anti-patterns."""

    def __init__(self, file_path: str, source_lines: list, mcp_context: bool):
        self.file_path = file_path
        self.source_lines = source_lines
        self.mcp_context = mcp_context
        self.violations = []
        self.skip_isinstance = is_excluded(file_path, "isinstance_hasattr")
        self.skip_dict_get = is_excluded(file_path, "dict_get")

    def _has_noqa(self, lineno: int) -> bool:
        if lineno < 1 or lineno > len(self.source_lines):
            return False
        return "# noqa" in self.source_lines[lineno - 1]

    def visit_Call(self, node):
        """Check for dict.get(key, default) with non-None default values."""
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
                        f"Line {node.lineno}: dict.get() with default value — "
                        f"use dict[key] to fail fast on missing keys"
                    )

        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        """Check for swallowed exceptions and fallback return values."""
        is_pass_only = (
            len(node.body) == 1
            and isinstance(node.body[0], ast.Pass)
        )

        is_empty_or_ellipsis = (
            len(node.body) == 1
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and node.body[0].value.value is ...
        )

        if (is_pass_only or is_empty_or_ellipsis) and not self._has_noqa(node.lineno):
            exception_type = "Exception" if node.type is None else ast.unparse(node.type)
            self.violations.append(
                f"Line {node.lineno}: Exception swallowing (except {exception_type}: pass) — "
                f"raise SystemOperationException instead"
            )

        # Check for fallback return values (return {}, [], None) in except body
        # Skip if MCP context — error dicts are valid MCP tool responses
        if not self.mcp_context:
            for stmt in node.body:
                self._check_fallback_return(stmt, node.lineno)

        self.generic_visit(node)

    def _check_fallback_return(self, node, except_lineno):
        """Check if a return statement returns a fallback value that masks errors."""
        if not isinstance(node, ast.Return) or node.value is None:
            return
        if self._has_noqa(node.lineno):
            return

        val = node.value
        is_fallback = False

        # return None
        if isinstance(val, ast.Constant) and val.value is None:
            is_fallback = True
        # return {} or return []
        elif isinstance(val, (ast.Dict, ast.List)) and not (
            (isinstance(val, ast.Dict) and val.keys)
            or (isinstance(val, ast.List) and val.elts)
        ):
            is_fallback = True

        if is_fallback:
            self.violations.append(
                f"Line {node.lineno}: Fallback return in except block — "
                f"`{ast.unparse(node.value)}` masks the real error. Re-raise or propagate."
            )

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
                        len(node.orelse) == 1
                        and isinstance(node.orelse[0], ast.Raise)
                    )

                    if not else_is_simple and not self._has_noqa(node.lineno):
                        self.violations.append(
                            f"Line {node.lineno}: {func_name}() with fallback else — "
                            f"masks type errors; expect the correct type or raise"
                        )

        self.generic_visit(node)


def check_content(content: str, file_path: str) -> list:
    try:
        source_lines = content.splitlines()
        tree = ast.parse(content)
    except SyntaxError:
        return []

    mcp_context = bool(MCP_INDICATORS.search(content))
    visitor = FallbackPatternVisitor(file_path, source_lines, mcp_context)
    visitor.visit(tree)
    return visitor.violations


def main():
    input_data = json.load(sys.stdin)

    tool_name = input_data['tool_name']
    tool_input = input_data['tool_input']

    if tool_name not in ('Edit', 'Write'):
        sys.exit(0)

    file_path = tool_input['file_path']
    if not file_path.endswith('.py'):
        sys.exit(0)

    # Auto-format after edit
    run_ruff_format(file_path)

    # Check written content for anti-patterns
    if tool_name == 'Write':
        content = tool_input['content']
    else:
        content = tool_input['new_string']

    if not content:
        sys.exit(0)

    violations = check_content(content, file_path)

    if violations:
        error_msg = (
            "FALLBACK PATTERN VIOLATION\n"
            "Code contains patterns that mask errors.\n\n"
            "Violations found:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            "\nFix: Use fail-fast patterns instead.\n"
            "- dict.get(k, default) → dict[k]\n"
            "- except: pass → raise SystemOperationException(..., e)\n"
            "- isinstance with else fallback → expect correct type or raise\n"
            "- return {}/[]/None in except → re-raise or propagate\n"
            "Note: Error dicts in MCP tool code are excluded automatically."
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
