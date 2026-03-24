#!/usr/bin/env python3
"""
Check module boundary rules to prevent architectural violations.

Rules enforced:
1. Connectors cannot import managers (infrastructure isolation)
2. DAOs cannot import managers (layer isolation)
3. MCP tools cannot import DAOs (must use managers)
4. Outreach core files cannot import domain modules (module isolation)
"""
import ast
import sys
from pathlib import Path

# Connectors should only import from infra, exceptions, models - not managers
CONNECTOR_FORBIDDEN_IMPORTS = [
    'melting.core.company_manager',
    'melting.core.contact_tracking_manager',
    'melting.core.job_tracking_manager',
    'melting.core.user_manager',
    'melting.core.task_manager',
    'melting.core.signals_manager',
    'melting.core.outreach',
]

# DAOs should never import managers
DAO_FORBIDDEN_IMPORTS = [
    'melting.core.company_manager',
    'melting.core.contact_tracking_manager',
    'melting.core.job_tracking_manager',
    'melting.core.user_manager',
    'melting.core.task_manager',
    'melting.core.signals_manager',
    'melting.core.outreach.outreach_manager',
    'melting.core.outreach.sequence_manager',
]

# MCP tools must use managers, not DAOs directly
MCP_TOOLS_FORBIDDEN_IMPORTS = [
    'melting.core.dao.companies_dao',
    'melting.core.dao.company_tracking_dao',
    'melting.core.dao.contact_tracking_dao',
    'melting.core.dao.job_tracking_dao',
    'melting.core.dao.users_dao',
    'melting.core.dao.tasks_dao',
    'melting.core.dao.signals_dao',
    'melting.core.dao.outreach_messages_dao',
    'melting.core.dao.outreach_templates_dao',
    'melting.core.dao.interview_dao',
]

# Outreach core files (non-Melting-specific) cannot import domain modules
# Exception: outreach_manager.py is the orchestrator and CAN import domain modules
OUTREACH_DOMAIN_IMPORTS = [
    'melting.core.user_manager',
    'melting.core.company_manager',
    'melting.core.contact_tracking_manager',
    'melting.core.task_manager',
    'melting.core.dao.users_dao',
    'melting.core.dao.companies_dao',
    'melting.connectors.gmail_client',
]

# Outreach files that ARE allowed to import Melting-specific modules
OUTREACH_MELTING_SPECIFIC_FILES = {
    'template_renderer.py',
    'template_manager.py',
    'email_handler.py',
    'outreach_manager.py',  # orchestrator - allowed to import domain
}


def _get_imports(tree: ast.AST) -> list[tuple[str, int]]:
    """Extract all imports from an AST tree as (module_path, line_number) tuples."""
    imports = []
    for node in ast.walk(tree):
        # AST node type checking requires isinstance
        if isinstance(node, ast.ImportFrom):  # noqa: ignore principle linter
            if node.module:
                imports.append((node.module, node.lineno))
        if isinstance(node, ast.Import):  # noqa: ignore principle linter
            for alias in node.names:
                imports.append((alias.name, node.lineno))
    return imports


def _check_forbidden_imports(
    filepath: Path,
    forbidden: list[str],
    rule_name: str
) -> list[str]:
    """Check a file for forbidden imports."""
    violations = []

    try:
        source = filepath.read_text()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError) as e:
        print(f"Warning: Could not parse {filepath}: {e}", file=sys.stderr)
        return []

    imports = _get_imports(tree)

    for module_path, lineno in imports:
        for forbidden_import in forbidden:
            if module_path.startswith(forbidden_import):
                violations.append(
                    f"{filepath}:{lineno}: {rule_name} - "
                    f"forbidden import '{module_path}'"
                )

    return violations


def check_connectors(root: Path) -> list[str]:
    """Check that connectors don't import managers."""
    violations = []
    connectors_path = root / 'connectors'

    if not connectors_path.exists():
        return []

    for pyfile in connectors_path.glob('*.py'):
        if pyfile.name == '__init__.py':
            continue
        violations.extend(_check_forbidden_imports(
            pyfile,
            CONNECTOR_FORBIDDEN_IMPORTS,
            "Connector importing manager"
        ))

    return violations


def check_daos(root: Path) -> list[str]:
    """Check that DAOs don't import managers."""
    violations = []
    dao_path = root / 'core' / 'dao'

    if not dao_path.exists():
        return []

    for pyfile in dao_path.glob('*.py'):
        if pyfile.name == '__init__.py':
            continue
        violations.extend(_check_forbidden_imports(
            pyfile,
            DAO_FORBIDDEN_IMPORTS,
            "DAO importing manager"
        ))

    return violations


def check_mcp_tools(root: Path) -> list[str]:
    """Check that MCP tools use managers, not DAOs."""
    violations = []
    tools_path = root / 'mcp_server' / 'tools'

    if not tools_path.exists():
        return []

    for pyfile in tools_path.glob('*.py'):
        if pyfile.name == '__init__.py':
            continue
        violations.extend(_check_forbidden_imports(
            pyfile,
            MCP_TOOLS_FORBIDDEN_IMPORTS,
            "MCP tool importing DAO"
        ))

    return violations


def check_outreach_boundaries(root: Path) -> list[str]:
    """Check outreach module isolation (non-Melting-specific files)."""
    violations = []
    outreach_path = root / 'core' / 'outreach'

    if not outreach_path.exists():
        return []

    outreach_files = list(outreach_path.rglob('*.py'))

    for filepath in outreach_files:
        if filepath.name == '__init__.py':
            continue
        if filepath.name in OUTREACH_MELTING_SPECIFIC_FILES:
            continue

        violations.extend(_check_forbidden_imports(
            filepath,
            OUTREACH_DOMAIN_IMPORTS,
            "Outreach core importing domain module"
        ))

    return violations


def check_sequence_manager_is_leaf(root: Path) -> list[str]:
    """Verify SequenceManager has no imports from other managers."""
    violations = []
    seq_manager = root / 'core' / 'outreach' / 'sequence_manager.py'

    if not seq_manager.exists():
        return []

    forbidden = [
        'melting.core.user_manager',
        'melting.core.company_manager',
        'melting.core.outreach.template_manager',
        'melting.core.outreach.outreach_manager',
        'melting.core.contact_tracking_manager',
        'melting.core.dao.users_dao',
        'melting.core.dao.companies_dao',
    ]

    violations.extend(_check_forbidden_imports(
        seq_manager,
        forbidden,
        "SequenceManager is not a leaf"
    ))

    return violations


def check_channel_protocol_isolation(root: Path) -> list[str]:
    """Verify channel protocol has zero melting-specific imports."""
    violations = []
    protocol = root / 'core' / 'outreach' / 'channels' / 'protocol.py'

    if not protocol.exists():
        return []

    try:
        source = protocol.read_text()
        tree = ast.parse(source)
    except (SyntaxError, UnicodeDecodeError):
        return []

    imports = _get_imports(tree)

    for module_path, lineno in imports:
        if module_path.startswith('melting'):
            violations.append(
                f"{protocol}:{lineno}: Channel protocol must not import "
                f"melting modules - found '{module_path}'"
            )

    return violations


def main():
    root = Path('src/melting')

    if not root.exists():
        print(f"Error: {root} does not exist", file=sys.stderr)
        sys.exit(1)

    violations = []

    # Run all boundary checks
    violations.extend(check_connectors(root))
    violations.extend(check_daos(root))
    violations.extend(check_mcp_tools(root))
    violations.extend(check_outreach_boundaries(root))
    violations.extend(check_sequence_manager_is_leaf(root))
    violations.extend(check_channel_protocol_isolation(root))

    if violations:
        print("Module Boundary Violations Found:")
        print("-" * 40)
        for v in violations:
            print(v)
        print(f"\nTotal: {len(violations)} violation(s)")
        sys.exit(1)
    else:
        print("No module boundary violations found")
        sys.exit(0)


if __name__ == '__main__':
    main()
