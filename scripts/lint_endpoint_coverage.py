#!/usr/bin/env python3
"""
Check endpoint coverage between frontend constants.ts and backend routes.

Compares API endpoints defined in frontend/src/lib/constants.ts with
backend FastAPI routes to detect:
- ERROR: Frontend endpoints not in backend (phantom endpoints)
- WARNING: Backend endpoints not in frontend (unused endpoints)
"""
import ast
import re
import sys
from pathlib import Path


def extract_frontend_endpoints(constants_file: Path) -> set:
    """Extract API endpoints from frontend constants.ts."""
    if not constants_file.exists():
        print(f"Warning: {constants_file} not found", file=sys.stderr)
        return set()

    content = constants_file.read_text()
    endpoints = set()

    # Match static endpoints: '/api/...'
    static_pattern = r"'(/api/[^']+)'"
    for match in re.finditer(static_pattern, content):
        endpoint = match.group(1)
        endpoint = endpoint.rstrip('/')
        endpoints.add(endpoint)

    # Match dynamic endpoints with template: `/api/.../${id}...`
    # Convert to pattern format: /api/companies/${id} -> /api/companies/{id}
    dynamic_pattern = r'`(/api/[^`]+)`'
    for match in re.finditer(dynamic_pattern, content):
        endpoint = match.group(1)
        # Convert ${...} to {id} for comparison
        endpoint = re.sub(r'\$\{[^}]+\}', '{id}', endpoint)
        # Strip query parameters (FastAPI handles these separately from path)
        endpoint = endpoint.split('?')[0]
        endpoint = endpoint.rstrip('/')
        endpoints.add(endpoint)

    return endpoints


def extract_main_prefixes(main_file: Path) -> dict:
    """Extract router prefixes from main.py include_router calls."""
    if not main_file.exists():
        return {}

    prefixes = {}

    try:
        content = main_file.read_text()
        tree = ast.parse(content)
    except (SyntaxError, UnicodeDecodeError):
        return {}

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            # Look for app.include_router(router, prefix="...")
            if isinstance(node.func, ast.Attribute) and node.func.attr == 'include_router':
                router_name = None
                prefix = ""

                # Get router name from first arg (e.g., auth.router)
                if node.args and isinstance(node.args[0], ast.Attribute):
                    router_name = node.args[0].value.id  # e.g., 'auth' from 'auth.router'

                # Get prefix from keyword args
                for keyword in node.keywords:
                    if keyword.arg == 'prefix' and isinstance(keyword.value, ast.Constant):
                        prefix = keyword.value.value

                if router_name:
                    prefixes[router_name] = prefix

    return prefixes


def extract_backend_endpoints(routes_dir: Path, main_file: Path) -> set:
    """Extract API endpoints from backend FastAPI routes."""
    if not routes_dir.exists():
        print(f"Warning: {routes_dir} not found", file=sys.stderr)
        return set()

    # Get prefixes from main.py
    main_prefixes = extract_main_prefixes(main_file)

    endpoints = set()

    for pyfile in routes_dir.glob('*.py'):
        if pyfile.name == '__init__.py':
            continue

        # Module name (e.g., 'auth' from 'auth.py')
        module_name = pyfile.stem

        try:
            content = pyfile.read_text()
            tree = ast.parse(content)
        except (SyntaxError, UnicodeDecodeError) as e:
            print(f"Warning: Could not parse {pyfile}: {e}", file=sys.stderr)
            continue

        # Find router prefix from APIRouter(prefix="...")
        router_prefix = ""
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id == 'APIRouter':
                    for keyword in node.keywords:
                        if keyword.arg == 'prefix' and isinstance(keyword.value, ast.Constant):
                            router_prefix = keyword.value.value

        # If no prefix in file, check main.py for prefix
        if not router_prefix and module_name in main_prefixes:
            router_prefix = main_prefixes[module_name]

        # Find route decorators: @router.get("/path"), @router.post("/path"), etc.
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for decorator in node.decorator_list:
                    # Handle @router.get("/path") and @handle_exceptions() decorators
                    route_decorator = None

                    if isinstance(decorator, ast.Call):
                        if isinstance(decorator.func, ast.Attribute):
                            if decorator.func.attr in ('get', 'post', 'put', 'delete', 'patch'):
                                route_decorator = decorator
                    elif isinstance(decorator, ast.Attribute):
                        # Handle @router.get without () - though this is invalid, just in case
                        pass

                    if route_decorator:
                        # Extract path from first argument
                        if route_decorator.args and isinstance(route_decorator.args[0], ast.Constant):
                            path = route_decorator.args[0].value
                            full_path = router_prefix + path
                            # Normalize: convert {var_name} to {id}
                            full_path = re.sub(r'\{[^}]+\}', '{id}', full_path)
                            full_path = full_path.rstrip('/')
                            if full_path:
                                endpoints.add(full_path)

    return endpoints


def main():
    frontend_constants = Path('frontend/src/lib/constants.ts')
    backend_routes = Path('src/melting/api/routes')
    main_file = Path('src/melting/api/servers/main.py')

    frontend_endpoints = extract_frontend_endpoints(frontend_constants)
    backend_endpoints = extract_backend_endpoints(backend_routes, main_file)

    if not frontend_endpoints and not backend_endpoints:
        print("Warning: No endpoints found in either frontend or backend")
        sys.exit(0)

    # Find mismatches
    frontend_only = frontend_endpoints - backend_endpoints
    backend_only = backend_endpoints - frontend_endpoints

    errors = []
    warnings = []

    # Frontend-only endpoints are errors (phantom endpoints)
    for endpoint in sorted(frontend_only):
        errors.append(f"ERROR: Frontend endpoint not in backend: {endpoint}")

    # Backend-only endpoints are warnings (possibly unused)
    for endpoint in sorted(backend_only):
        warnings.append(f"WARNING: Backend endpoint not in frontend: {endpoint}")

    # Output results
    if errors or warnings:
        print("Endpoint Coverage Check Results:")
        print("-" * 40)

        for error in errors:
            print(error)
        for warning in warnings:
            print(warning)

        print("\nSummary:")
        print(f"  Frontend endpoints: {len(frontend_endpoints)}")
        print(f"  Backend endpoints: {len(backend_endpoints)}")
        print(f"  Matched: {len(frontend_endpoints & backend_endpoints)}")
        print(f"  Errors (frontend only): {len(frontend_only)}")
        print(f"  Warnings (backend only): {len(backend_only)}")

        # Exit with error only if there are phantom frontend endpoints
        if errors:
            sys.exit(1)
        else:
            sys.exit(0)
    else:
        print(f"✓ All {len(frontend_endpoints)} frontend endpoints matched in backend")
        sys.exit(0)


if __name__ == '__main__':
    main()
