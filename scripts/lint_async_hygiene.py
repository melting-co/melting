#!/usr/bin/env python3
"""Check that async functions don't use blocking calls."""
import ast
import sys
from pathlib import Path

BLOCKING_MODULES = {'requests', 'urllib.request', 'http.client'}
BLOCKING_CALLS = {'time.sleep', 'os.system', 'subprocess.run', 'subprocess.call'}


class AsyncHygieneVisitor(ast.NodeVisitor):
    """AST visitor to detect blocking calls in async functions."""

    def __init__(self, filepath: Path, source_lines: list[str]):
        self.filepath = filepath
        self.source_lines = source_lines
        self.violations = []
        self.in_async_func = False

    def _has_noqa(self, lineno: int) -> bool:
        if lineno < 1 or lineno > len(self.source_lines):
            return False
        return '# noqa' in self.source_lines[lineno - 1]

    def visit_AsyncFunctionDef(self, node):
        self.in_async_func = True
        self.generic_visit(node)
        self.in_async_func = False

    def visit_Call(self, node):
        if not self.in_async_func:
            self.generic_visit(node)
            return

        call_name = None

        # time.sleep(...) or requests.get(...)
        if isinstance(node.func, ast.Attribute):  # noqa: ignore principle linter
            if isinstance(node.func.value, ast.Name):  # noqa: ignore principle linter
                call_name = f"{node.func.value.id}.{node.func.attr}"

        if call_name and not self._has_noqa(node.lineno):
            if call_name in BLOCKING_CALLS:
                self.violations.append(
                    f"{self.filepath}:{node.lineno}: Blocking call {call_name}() in async function"
                )
            elif call_name.split('.')[0] in BLOCKING_MODULES:
                self.violations.append(
                    f"{self.filepath}:{node.lineno}: Blocking module {call_name}() in async function"
                )

        self.generic_visit(node)

    def visit_Import(self, node):
        if not self.in_async_func:
            return
        for alias in node.names:
            if alias.name in BLOCKING_MODULES and not self._has_noqa(node.lineno):
                self.violations.append(
                    f"{self.filepath}:{node.lineno}: Import of blocking module '{alias.name}' "
                    f"in async context - use aiohttp/httpx instead"
                )


def check_file(filepath: Path) -> list:
    """Check a single file for async hygiene violations."""
    try:
        source = filepath.read_text()
        source_lines = source.splitlines()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    visitor = AsyncHygieneVisitor(filepath, source_lines)
    visitor.visit(tree)
    return visitor.violations


def main():
    src_dir = Path('src/melting')

    if not src_dir.exists():
        print(f"Error: {src_dir} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    for pyfile in src_dir.glob('**/*.py'):
        if '__pycache__' in str(pyfile):
            continue
        violations.extend(check_file(pyfile))

    if violations:
        print("Async Hygiene Violations Found:")
        print("-" * 40)
        for v in violations:
            print(v)
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("No async hygiene violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
