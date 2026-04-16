#!/usr/bin/env python3
"""
Check DAO import rules:

1. Routes must not import DAOs (must go through Managers)
2. Managers must not import other managers' DAOs (cross-domain access)

Architecture: Routes → Managers → DAOs (each manager owns specific DAOs)
"""
import ast
import sys
from pathlib import Path

# Paths where DAO imports are NOT allowed at all
RESTRICTED_PATHS = ['api/routes/']

# Manager-to-DAO ownership: allowed DAO imports per manager
MANAGER_DAO_OWNERSHIP = {
    'company_manager': ['companies_dao', 'base_dao'],
    'company_tracking_manager': ['company_tracking_dao', 'companies_dao', 'contact_tracking_dao', 'job_tracking_dao', 'base_dao'],
    'job_tracking_manager': ['job_tracking_dao', 'companies_dao', 'interview_dao', 'base_dao'],
    'contact_tracking_manager': ['contact_tracking_dao', 'companies_dao', 'outreach_messages_dao', 'base_dao'],
    'user_manager': ['users_dao', 'base_dao'],
    'admin_manager': ['admin_dao', 'users_dao', 'api_usage_dao', 'agent_runs_dao', 'platform_credits_dao', 'base_dao'],
    'task_manager': ['tasks_dao', 'base_dao'],
    'interview_manager': ['interview_dao', 'job_tracking_dao', 'companies_dao', 'base_dao'],
    'signals_manager': ['signals_dao', 'pending_signals_dao', 'companies_dao', 'base_dao'],
    'mcp_oauth_manager': ['mcp_oauth_dao', 'base_dao'],
    'application_manager': ['companies_dao', 'job_tracking_dao', 'users_dao', 'base_dao'],
    'cover_letter_manager': ['companies_dao', 'job_tracking_dao', 'base_dao'],
    'resume_generator_manager': ['companies_dao', 'job_tracking_dao', 'base_dao'],
    'agent_manager': ['agent_runs_dao', 'chat_messages_dao', 'chat_sessions_dao', 'platform_credits_dao', 'users_dao', 'base_dao'],
}


def _extract_dao_name(module_path: str) -> str | None:
    """Extract DAO name from import path like 'melting.core.dao.companies_dao'."""
    if 'melting.core.dao' not in module_path:
        return None
    parts = module_path.split('.')
    if len(parts) >= 4 and parts[-1].endswith('_dao'):
        return parts[-1]
    return None


def check_route_file(filepath: Path) -> list:
    """Check a route file for any DAO imports (not allowed)."""
    violations = []

    try:
        source = filepath.read_text()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    # AST node type checking requires isinstance - not a fallback pattern
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):  # noqa: ignore principle linter
            if node.module and 'melting.core.dao' in node.module:
                violations.append(
                    f"{filepath}:{node.lineno}: DAO import violation - "
                    f"routes must use managers, not DAOs directly"
                )
        if isinstance(node, ast.Import):  # noqa: ignore principle linter
            for alias in node.names:
                if 'melting.core.dao' in alias.name:
                    violations.append(
                        f"{filepath}:{node.lineno}: DAO import violation - "
                        f"routes must use managers, not DAOs directly"
                    )

    return violations


def check_manager_file(filepath: Path) -> list:
    """Check a manager file for cross-domain DAO imports."""
    violations = []

    # Extract manager name from filename
    manager_name = filepath.stem  # e.g., 'company_manager'

    # Get allowed DAOs for this manager
    allowed_daos = MANAGER_DAO_OWNERSHIP.get(manager_name)
    if allowed_daos is None:
        # Unknown manager - skip checking (might be new)
        return []

    try:
        source = filepath.read_text()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    # AST node type checking requires isinstance - not a fallback pattern
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):  # noqa: ignore principle linter
            if node.module and 'melting.core.dao' in node.module:
                dao_name = _extract_dao_name(node.module)
                if dao_name and dao_name not in allowed_daos:
                    violations.append(
                        f"{filepath}:{node.lineno}: Cross-domain DAO import - "
                        f"{manager_name} importing {dao_name} (allowed: {', '.join(allowed_daos)})"
                    )
        if isinstance(node, ast.Import):  # noqa: ignore principle linter
            for alias in node.names:
                if 'melting.core.dao' in alias.name:
                    dao_name = _extract_dao_name(alias.name)
                    if dao_name and dao_name not in allowed_daos:
                        violations.append(
                            f"{filepath}:{node.lineno}: Cross-domain DAO import - "
                            f"{manager_name} importing {dao_name} (allowed: {', '.join(allowed_daos)})"
                        )

    return violations


def main():
    root = Path('src/melting')

    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    # Check routes don't import DAOs at all
    for pattern in RESTRICTED_PATHS:
        search_path = root / pattern.rstrip('/')
        if search_path.exists():
            for pyfile in search_path.glob('**/*.py'):
                violations.extend(check_route_file(pyfile))

    # Check managers only import their own DAOs
    manager_path = root / 'core'
    if manager_path.exists():
        for pyfile in manager_path.glob('**/*_manager.py'):
            violations.extend(check_manager_file(pyfile))

    if violations:
        print("DAO Usage Violations Found:")
        print("-" * 40)
        for v in violations:
            print(v)
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("No DAO usage violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
