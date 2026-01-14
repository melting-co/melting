#!/usr/bin/env python3
"""
Check endpoint coverage between frontend constants.ts and backend routes.

Compares API endpoints defined in frontend_v2/src/lib/constants.ts with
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
    """Extract router prefixes from main.py include_router calls.

    Returns dict mapping both:
    - Simple module name (e.g., 'auth') to prefix
    - Aliased names (e.g., 'tracking_companies') to prefix
    - Resolved paths (e.g., 'tracking/companies') to prefix for subdirectory routes
    """
    if not main_file.exists():
        return {}

    prefixes = {}
    import_aliases = {}  # Maps alias -> original module path

    try:
        content = main_file.read_text()
        tree = ast.parse(content)
    except (SyntaxError, UnicodeDecodeError):
        return {}

    # First pass: collect import aliases
    # e.g., "from melting_v2.api.routes.tracking import companies as tracking_companies"
    for node in ast.walk(tree):
        # AST node type checking required for parsing  # noqa: ignore principle linter
        if isinstance(node, ast.ImportFrom):
            if node.module and 'routes' in node.module:
                for alias in node.names:
                    # alias.name is the original name, alias.asname is the alias (or None)
                    key = alias.asname if alias.asname else alias.name
                    # Extract path after 'routes.' - e.g., 'tracking' from 'melting_v2.api.routes.tracking'
                    parts = node.module.split('routes.')
                    if len(parts) > 1:
                        subpath = parts[1]  # e.g., 'tracking'
                        # Full path is subpath/module_name, e.g., 'tracking/companies'
                        import_aliases[key] = f"{subpath}/{alias.name}"
                    else:
                        import_aliases[key] = alias.name

    # Second pass: collect include_router prefixes
    for node in ast.walk(tree):
        # AST node type checking required for parsing  # noqa: ignore principle linter
        if isinstance(node, ast.Call):
            # Look for app.include_router(router, prefix="...")
            if isinstance(node.func, ast.Attribute) and node.func.attr == 'include_router':
                router_name = None
                prefix = ""

                # Get router name from first arg (e.g., auth.router or tracking_companies.router)
                if node.args and isinstance(node.args[0], ast.Attribute):
                    router_name = node.args[0].value.id

                # Get prefix from keyword args
                for keyword in node.keywords:
                    if keyword.arg == 'prefix' and isinstance(keyword.value, ast.Constant):
                        prefix = keyword.value.value

                if router_name:
                    # Store by alias name
                    prefixes[router_name] = prefix
                    # Also store by resolved path if this is an aliased import
                    if router_name in import_aliases:
                        prefixes[import_aliases[router_name]] = prefix

    return prefixes


def extract_backend_endpoints(routes_dir: Path, main_file: Path) -> set:
    """Extract API endpoints from backend FastAPI routes."""
    if not routes_dir.exists():
        print(f"Warning: {routes_dir} not found", file=sys.stderr)
        return set()

    # Get prefixes from main.py
    main_prefixes = extract_main_prefixes(main_file)

    endpoints = set()

    for pyfile in routes_dir.glob('**/*.py'):
        if pyfile.name == '__init__.py':
            continue

        # Module name (e.g., 'auth' from 'auth.py')
        module_name = pyfile.stem

        # Relative path from routes_dir (e.g., 'tracking/companies' for routes/tracking/companies.py)
        rel_path = pyfile.relative_to(routes_dir).with_suffix('')
        rel_path_str = str(rel_path).replace('\\', '/')  # Normalize for Windows

        try:
            content = pyfile.read_text()
            tree = ast.parse(content)
        except (SyntaxError, UnicodeDecodeError) as e:
            print(f"Warning: Could not parse {pyfile}: {e}", file=sys.stderr)
            continue

        # Find ALL router definitions and their prefixes
        # Maps router variable name -> prefix (e.g., "messages_router" -> "/api/messages")
        router_prefixes = {}

        for node in ast.walk(tree):
            # Look for: router = APIRouter(prefix="...") or xxx_router = APIRouter(prefix="...")
            # AST node type checking required for parsing  # noqa: ignore principle linter
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and isinstance(node.value, ast.Call):
                        if isinstance(node.value.func, ast.Name) and node.value.func.id == 'APIRouter':
                            router_name = target.id
                            prefix = ""
                            for keyword in node.value.keywords:
                                if keyword.arg == 'prefix' and isinstance(keyword.value, ast.Constant):
                                    prefix = keyword.value.value
                            router_prefixes[router_name] = prefix

        # For routers with no prefix in the file, check main.py for prefix
        # This handles cases like auth.py where router = APIRouter() but main.py adds prefix
        # Check both simple module name and relative path (for subdirectory routes)
        lookup_key = None
        if rel_path_str in main_prefixes:
            lookup_key = rel_path_str  # e.g., 'tracking/companies'
        elif module_name in main_prefixes:
            lookup_key = module_name  # e.g., 'auth'

        if lookup_key:
            for router_name, prefix in router_prefixes.items():
                if not prefix:  # Router has no prefix defined in file
                    router_prefixes[router_name] = main_prefixes[lookup_key]

        # Find route decorators: @router.get("/path"), @xxx_router.post("/path"), etc.
        for node in ast.walk(tree):
            # AST node type checking required for parsing  # noqa: ignore principle linter
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for decorator in node.decorator_list:
                    route_decorator = None
                    router_name = None

                    if isinstance(decorator, ast.Call):
                        if isinstance(decorator.func, ast.Attribute):
                            if decorator.func.attr in ('get', 'post', 'put', 'delete', 'patch'):
                                route_decorator = decorator
                                # Get the router name (e.g., "router" from @router.get or "messages_router" from @messages_router.get)
                                if isinstance(decorator.func.value, ast.Name):
                                    router_name = decorator.func.value.id

                    if route_decorator and router_name:
                        # Get prefix for this specific router
                        # Router might not have a prefix (empty string is valid)
                        router_prefix = ""
                        if router_name in router_prefixes:
                            router_prefix = router_prefixes[router_name]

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
    frontend_constants = Path('frontend_v2/src/lib/constants.ts')
    backend_routes = Path('src/melting_v2/api/routes')
    main_file = Path('src/melting_v2/api/servers/main.py')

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
        print(f"All {len(frontend_endpoints)} frontend endpoints matched in backend")
        sys.exit(0)


if __name__ == '__main__':
    main()
