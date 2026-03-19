#!/usr/bin/env python3
"""Check that all route functions have @handle_exceptions decorator."""
import ast
import sys
from pathlib import Path

ROUTE_DECORATORS = {'get', 'post', 'put', 'patch', 'delete'}
EXCLUDED_FILES = [
    'frontend.py',
    'mcp_oauth.py',
    'gmail.py',
]
EXCLUDED_ROUTE_PATTERNS = ['_events', 'events']


class RouteDecoratorVisitor(ast.NodeVisitor):
    """AST visitor to check route functions have @handle_exceptions."""

    def __init__(self, filepath: Path, source_lines: list[str]):
        self.filepath = filepath
        self.source_lines = source_lines
        self.violations = []

    def _has_noqa(self, lineno: int) -> bool:
        if lineno < 1 or lineno > len(self.source_lines):
            return False
        return '# noqa' in self.source_lines[lineno - 1]

    def _is_route_decorator(self, decorator) -> bool:
        """Check if decorator is @router.get/post/etc."""
        if isinstance(decorator, ast.Call):  # noqa: ignore principle linter
            decorator = decorator.func
        if isinstance(decorator, ast.Attribute):  # noqa: ignore principle linter
            return decorator.attr in ROUTE_DECORATORS
        return False

    def _has_handle_exceptions(self, decorators) -> bool:
        """Check if @handle_exceptions is in decorator list."""
        for d in decorators:
            if isinstance(d, ast.Name) and d.id == 'handle_exceptions':  # noqa: ignore principle linter
                return True
            if isinstance(d, ast.Call):  # noqa: ignore principle linter
                if isinstance(d.func, ast.Name) and d.func.id == 'handle_exceptions':  # noqa: ignore principle linter
                    return True
        return False

    def visit_FunctionDef(self, node):
        self._check_function(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self._check_function(node)
        self.generic_visit(node)

    def _check_function(self, node):
        is_route = any(self._is_route_decorator(d) for d in node.decorator_list)
        if not is_route:
            return

        for pattern in EXCLUDED_ROUTE_PATTERNS:
            if pattern in node.name:
                return

        has_handler = self._has_handle_exceptions(node.decorator_list)
        if not has_handler and not self._has_noqa(node.lineno):
            self.violations.append(
                f"{self.filepath}:{node.lineno}: Route '{node.name}' missing @handle_exceptions"
            )


def check_file(filepath: Path) -> list:
    """Check a single file for missing @handle_exceptions."""
    try:
        source = filepath.read_text()
        source_lines = source.splitlines()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    visitor = RouteDecoratorVisitor(filepath, source_lines)
    visitor.visit(tree)
    return visitor.violations


def main():
    routes_dir = Path('src/melting/api/routes')

    if not routes_dir.exists():
        print(f"Error: {routes_dir} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    for pyfile in routes_dir.glob('**/*.py'):
        if '__pycache__' in str(pyfile):
            continue
        if pyfile.name in EXCLUDED_FILES:
            continue
        violations.extend(check_file(pyfile))

    if violations:
        print("Route Decorator Violations Found:")
        print("-" * 40)
        for v in violations:
            print(v)
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("No route decorator violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
