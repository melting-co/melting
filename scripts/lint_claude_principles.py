#!/usr/bin/env python3
"""
Check for anti-patterns documented in CLAUDE.md.

Detects:
- dict.get(key, default) - use dict[key] to fail fast
- except: pass - raise SystemOperationException
- isinstance/hasattr with fallback else - masks type errors
- return {"error": ...} - raise exceptions, not error dicts
"""
import ast
import sys
from pathlib import Path

# File exclusions by rule type
FILE_EXCLUSIONS = {
    "isinstance_hasattr": [
        "src/melting/api/response_handler.py",
        "src/melting/core/utils/jsonb_utils.py",
        "src/melting/core/dao/companies_dao.py",
        "src/melting/core/signals_manager.py",
    ],
    "dict_get": [
        "src/melting/connectors/gmail_client.py",
        "src/melting/connectors/apollo_client.py",
        "src/melting/api/response_handler.py",
        "src/melting/core/auth/auth_config.py",
        "src/melting/api/servers/main.py",
        "src/melting/core/auth/auth_middleware.py",
        "src/melting/core/company_manager.py",
        "src/melting/core/sequence_manager.py",
        "src/melting/core/dao/contact_tracking_dao.py",
        "src/melting/core/signals_manager.py",
    ],
    "error_dict": [
        # Application manager - returns structured API responses with error info
        "src/melting/core/application_manager.py",
        # Connectors - return error dicts as API response format
        "src/melting/connectors/scraper_client.py",
        # MCP tools - return tool results with status/error structure
        "src/melting/mcp_server/",
        # Capture manager - WebSocket handler returns structured error to extension
        "src/melting/core/capture_manager.py",
    ],
}


def _is_excluded(filepath: Path, rule: str) -> bool:
    """Check if a file is excluded from a specific rule."""
    if rule not in FILE_EXCLUSIONS:
        return False
    filepath_str = str(filepath)
    for excluded in FILE_EXCLUSIONS[rule]:
        if filepath_str.endswith(excluded.replace("src/melting/", "")):
            return True
        if excluded in filepath_str:
            return True
    return False


class ClaudePrinciplesVisitor(ast.NodeVisitor):
    """AST visitor to detect CLAUDE.md anti-patterns."""

    def __init__(self, filepath: Path, source_lines: list[str]):
        self.filepath = filepath
        self.source_lines = source_lines
        self.violations = []
        self.skip_isinstance = _is_excluded(filepath, "isinstance_hasattr")
        self.skip_dict_get = _is_excluded(filepath, "dict_get")
        self.skip_error_dict = _is_excluded(filepath, "error_dict")

    def _has_noqa(self, lineno: int) -> bool:
        """Check if line has a # noqa: ignore principle linter comment."""
        if lineno < 1 or lineno > len(self.source_lines):
            return False
        line = self.source_lines[lineno - 1]
        return "# noqa: ignore principle linter" in line

    def visit_Call(self, node):
        """Check for dict.get(key, default) with default values."""
        if self.skip_dict_get:
            self.generic_visit(node)
            return

        # Detect: dict.get('key', default_value)
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'get':
            # Check if there's a second argument (the default)
            if len(node.args) >= 2 or any(kw.arg == 'default' for kw in node.keywords):
                # Allow None as default (that's explicit)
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
                        f"{self.filepath}:{node.lineno}: dict.get() with default value - "
                        f"use dict[key] to fail fast on missing keys"
                    )

        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        """Check for swallowed exceptions."""
        # Check if the except block is just 'pass' or empty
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
                f"{self.filepath}:{node.lineno}: Exception swallowing (except {exception_type}: pass) - "
                f"raise SystemOperationException instead"
            )

        self.generic_visit(node)

    def visit_If(self, node):
        """Check for isinstance/hasattr with fallback else."""
        if self.skip_isinstance:
            self.generic_visit(node)
            return

        # Detect: if isinstance(x, Type): ... else: fallback
        # or: if hasattr(x, 'attr'): ... else: fallback
        if isinstance(node.test, ast.Call):  # noqa: ignore principle linter
            if isinstance(node.test.func, ast.Name):  # noqa: ignore principle linter
                func_name = node.test.func.id
                if func_name in ('isinstance', 'hasattr') and node.orelse:
                    else_is_simple = (
                        len(node.orelse) == 1 and
                        isinstance(node.orelse[0], ast.Raise)  # noqa: ignore principle linter
                    )

                    if not else_is_simple and not self._has_noqa(node.lineno):
                        self.violations.append(
                            f"{self.filepath}:{node.lineno}: {func_name}() with fallback else - "
                            f"masks type errors; expect the correct type or raise"
                        )

        self.generic_visit(node)

    def visit_Return(self, node):
        """Check for error dict returns like return {'error': ...}."""
        if self.skip_error_dict or node.value is None:
            self.generic_visit(node)
            return

        # Detect: return {"error": ...} - only flag "error" key, not "status"
        if isinstance(node.value, ast.Dict):  # noqa: ignore principle linter
            for key in node.value.keys:
                if isinstance(key, ast.Constant) and key.value == 'error':  # noqa: ignore principle linter
                    if not self._has_noqa(node.lineno):
                        self.violations.append(
                            f"{self.filepath}:{node.lineno}: Error dict return - "
                            f"raise an exception instead of returning {{'error': ...}}"
                        )
                    break

        self.generic_visit(node)


def check_file(filepath: Path) -> list:
    """Check a single file for CLAUDE.md principle violations."""
    try:
        source = filepath.read_text()
        source_lines = source.splitlines()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    visitor = ClaudePrinciplesVisitor(filepath, source_lines)
    visitor.visit(tree)
    return visitor.violations


def main():
    src_dir = Path('src/melting')

    if not src_dir.exists():
        print(f"Error: {src_dir} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    # Check all Python files in src/melting
    for pyfile in src_dir.glob('**/*.py'):
        # Skip __pycache__ directories
        if '__pycache__' in str(pyfile):
            continue
        violations.extend(check_file(pyfile))

    if violations:
        print("CLAUDE.md Principle Violations Found:")
        print("-" * 40)

        # Group by type
        dict_get_violations = [v for v in violations if 'dict.get()' in v]
        exception_violations = [v for v in violations if 'Exception swallowing' in v]
        isinstance_violations = [v for v in violations if 'isinstance' in v or 'hasattr' in v]
        error_dict_violations = [v for v in violations if 'Error dict' in v]

        if dict_get_violations:
            print("\n[dict.get() with defaults]")
            for v in dict_get_violations[:10]:
                print(v)
            if len(dict_get_violations) > 10:
                print(f"  ... and {len(dict_get_violations) - 10} more")

        if exception_violations:
            print("\n[Exception swallowing]")
            for v in exception_violations:
                print(v)

        if isinstance_violations:
            print("\n[isinstance/hasattr with fallback]")
            for v in isinstance_violations[:10]:
                print(v)
            if len(isinstance_violations) > 10:
                print(f"  ... and {len(isinstance_violations) - 10} more")

        if error_dict_violations:
            print("\n[Error dict returns]")
            for v in error_dict_violations[:10]:
                print(v)
            if len(error_dict_violations) > 10:
                print(f"  ... and {len(error_dict_violations) - 10} more")

        print(f"\nTotal: {len(violations)} violation(s)")
        print(f"  - dict.get(): {len(dict_get_violations)}")
        print(f"  - Exception swallowing: {len(exception_violations)}")
        print(f"  - isinstance/hasattr: {len(isinstance_violations)}")
        print(f"  - Error dict: {len(error_dict_violations)}")

        sys.exit(1)
    else:
        print("No CLAUDE.md principle violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
