#!/usr/bin/env python3
"""
PostToolUse hook: Detect circular import dependencies.

Detects:
- Direct circular imports: A imports B, B imports A
- Ignores TYPE_CHECKING imports (design-time only)
- Ignores late imports inside functions (intentional pattern)

Exit codes:
- 0: No circular dependencies detected
- 2: Circular dependency detected, block with feedback
"""
import ast
import json
import os
import sys
from pathlib import Path


def get_project_root() -> Path:
    """Get the project root directory."""
    cwd = os.environ.get('CLAUDE_PROJECT_DIR', os.getcwd())
    return Path(cwd)


def module_to_filepath(module: str, project_root: Path) -> Path | None:
    """Convert a module path to a file path."""
    # Convert melting.core.jobs to src/melting/core/jobs.py or __init__.py
    parts = module.split('.')

    # Try as a module file
    module_path = project_root / 'src' / '/'.join(parts)
    if module_path.with_suffix('.py').exists():
        return module_path.with_suffix('.py')

    # Try as a package __init__.py
    init_path = module_path / '__init__.py'
    if init_path.exists():
        return init_path

    return None


def filepath_to_module(filepath: Path, project_root: Path) -> str | None:
    """Convert a file path to a module path."""
    try:
        rel_path = filepath.relative_to(project_root / 'src')
        parts = rel_path.with_suffix('').parts
        if parts[-1] == '__init__':
            parts = parts[:-1]
        return '.'.join(parts)
    except ValueError:
        return None


class ImportVisitor(ast.NodeVisitor):
    """Extract top-level imports from a module."""

    def __init__(self):
        self.imports = set()
        self.in_type_checking = False
        self.in_function = False

    def visit_If(self, node):
        """Track if we're inside TYPE_CHECKING block."""
        # Check for: if TYPE_CHECKING:
        if (isinstance(node.test, ast.Name) and node.test.id == 'TYPE_CHECKING'):
            self.in_type_checking = True
            self.generic_visit(node)
            self.in_type_checking = False
            return

        # Check for: if typing.TYPE_CHECKING:
        if (isinstance(node.test, ast.Attribute) and
            node.test.attr == 'TYPE_CHECKING'):
            self.in_type_checking = True
            self.generic_visit(node)
            self.in_type_checking = False
            return

        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        """Track if we're inside a function (late imports allowed)."""
        old_in_function = self.in_function
        self.in_function = True
        self.generic_visit(node)
        self.in_function = old_in_function

    def visit_AsyncFunctionDef(self, node):
        """Track if we're inside an async function."""
        self.visit_FunctionDef(node)

    def visit_ImportFrom(self, node):
        """Record from X import Y statements."""
        if self.in_type_checking or self.in_function:
            return

        if node.module and node.module.startswith('melting'):
            self.imports.add(node.module)

    def visit_Import(self, node):
        """Record import X statements."""
        if self.in_type_checking or self.in_function:
            return

        for alias in node.names:
            if alias.name.startswith('melting'):
                self.imports.add(alias.name)


def get_imports(filepath: Path) -> set:
    """Get all melting.* imports from a file."""
    try:
        content = filepath.read_text()
        tree = ast.parse(content)
    except (SyntaxError, FileNotFoundError, UnicodeDecodeError):
        return set()

    visitor = ImportVisitor()
    visitor.visit(tree)
    return visitor.imports


def check_circular_imports(edited_file: Path, project_root: Path) -> list:
    """Check if the edited file creates circular imports."""
    violations = []

    edited_module = filepath_to_module(edited_file, project_root)
    if not edited_module:
        return violations

    # Get imports from the edited file
    edited_imports = get_imports(edited_file)

    # For each imported module, check if it imports the edited file
    for imported_module in edited_imports:
        imported_filepath = module_to_filepath(imported_module, project_root)
        if not imported_filepath:
            continue

        # Get that module's imports
        their_imports = get_imports(imported_filepath)

        # Check if they import us (or a parent module of us)
        for their_import in their_imports:
            if edited_module.startswith(their_import) or their_import.startswith(edited_module):
                violations.append(
                    f"Circular import detected:\n"
                    f"  {edited_module} imports {imported_module}\n"
                    f"  {imported_module} imports {their_import}"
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

    # Only check melting source files
    if '/src/melting/' not in file_path and 'src/melting/' not in file_path:
        sys.exit(0)

    project_root = get_project_root()
    edited_file = Path(file_path)

    # For PostToolUse, the file has been written, so we can check it
    if not edited_file.exists():
        sys.exit(0)

    violations = check_circular_imports(edited_file, project_root)

    if violations:
        error_msg = (
            "CIRCULAR IMPORT VIOLATION\n"
            "Edit introduces circular imports between modules.\n\n"
            "Violations found:\n"
        )
        for v in violations:
            error_msg += f"  - {v}\n"
        error_msg += (
            "\nFix options:\n"
            "1. Move import inside function (late import)\n"
            "2. Use TYPE_CHECKING for type hints only\n"
            "3. Restructure to break the cycle"
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
