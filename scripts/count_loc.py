#!/usr/bin/env python3
"""
Count lines of code in the Melting V2 codebase.

Scans only V2 directories:
- src/melting_v2/
- frontend_v2/
- tests_v2/
- services/ (scraper microservice)
- scripts/ (excluding v1_archive)

Excludes:
- V1 code (src/melting/, frontend/, tests/)
- Virtual environment (venv/)
- Git metadata (.git/)
- __pycache__ and .pyc files
- node_modules/
- Build artifacts

Counts:
- Python files (.py)
- TypeScript/JavaScript files (.ts, .tsx, .js, .jsx)
- SQL files (.sql)
- Shell scripts (.sh)
"""

from pathlib import Path
from typing import Dict, List, Tuple


class LOCCounter:
    """Lines of code counter for Melting V2 codebase."""

    # File extensions to count
    EXTENSIONS = {
        'python': ['.py'],
        'typescript': ['.ts', '.tsx'],
        'javascript': ['.js', '.jsx'],
        'sql': ['.sql'],
        'shell': ['.sh'],
    }

    # Directories to exclude entirely
    EXCLUDE_DIRS = {
        'venv', '.git', '__pycache__', 'node_modules',
        '.pytest_cache', '.mypy_cache', 'dist', 'build',
        # V1 directories
        'melting',  # src/melting/ (V1 backend)
        'v1_archive',  # scripts/v1_archive/
    }

    # Top-level directories to exclude (V1 code)
    EXCLUDE_TOP_LEVEL = {
        'frontend',  # V1 frontend
        'tests',  # V1 tests
    }

    # Files to exclude
    EXCLUDE_FILES = {
        '.pyc', '.pyo', '.pyd'
    }

    def __init__(self, root_dir: str):
        self.root_dir = Path(root_dir)

    def should_exclude_path(self, path: Path) -> bool:
        """Check if path should be excluded from counting."""
        try:
            rel_path = path.relative_to(self.root_dir)
        except ValueError:
            return True

        # Check top-level directory exclusions (V1 code)
        if rel_path.parts and rel_path.parts[0] in self.EXCLUDE_TOP_LEVEL:
            return True

        # Check if any parent directory is excluded
        for part in rel_path.parts:
            if part in self.EXCLUDE_DIRS:
                return True

        # Check if file extension is excluded
        if path.suffix in self.EXCLUDE_FILES:
            return True

        return False

    def count_lines(self, file_path: Path) -> int:
        """Return total line count, handling encoding errors gracefully."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return sum(1 for _ in f)
        except Exception as e:
            print(f"Warning: Could not read {file_path}: {e}")
            return 0

    def get_language(self, file_path: Path) -> str:
        """Determine language from file extension."""
        ext = file_path.suffix.lower()
        for language, extensions in self.EXTENSIONS.items():
            if ext in extensions:
                return language
        return 'other'

    def scan_directory(self) -> Dict[str, List[Tuple[Path, int]]]:
        """Scan directory and count lines by language."""
        results = {lang: [] for lang in self.EXTENSIONS.keys()}
        results['other'] = []

        for file_path in self.root_dir.rglob('*'):
            # Skip directories
            if not file_path.is_file():
                continue

            # Skip excluded paths
            if self.should_exclude_path(file_path):
                continue

            # Count lines
            language = self.get_language(file_path)
            line_count = self.count_lines(file_path)

            if line_count > 0:
                results[language].append((file_path, line_count))

        return results

    def print_results(self, results: Dict[str, List[Tuple[Path, int]]]):
        """Print formatted results."""
        print("=" * 80)
        print("MELTING V2 - LINES OF CODE REPORT")
        print("=" * 80)
        print()

        total_lines = 0
        total_files = 0

        # Print by language
        for language in sorted(self.EXTENSIONS.keys()):
            files = results[language]
            if not files:
                continue

            lang_lines = sum(count for _, count in files)
            total_lines += lang_lines
            total_files += len(files)

            print(f"{language.upper()}")
            print("-" * 80)

            # Sort files by line count (descending)
            files.sort(key=lambda x: x[1], reverse=True)

            for file_path, count in files:
                # Get relative path
                rel_path = file_path.relative_to(self.root_dir)
                print(f"  {count:6,} lines  {rel_path}")

            print(f"  {'-' * 78}")
            print(f"  {lang_lines:6,} lines  ({len(files)} files)")
            print()

        # Print summary
        print("=" * 80)
        print(f"TOTAL: {total_lines:,} lines across {total_files} files")
        print("=" * 80)
        print()

        # Print breakdown by directory
        self.print_directory_breakdown(results)

    def print_directory_breakdown(self, results: Dict[str, List[Tuple[Path, int]]]):
        """Print breakdown by top-level directory."""
        print("BREAKDOWN BY DIRECTORY")
        print("-" * 80)

        dir_stats = {}

        for language, files in results.items():
            if language == 'other':
                continue

            for file_path, count in files:
                rel_path = file_path.relative_to(self.root_dir)

                # Get top-level directory
                if len(rel_path.parts) > 1:
                    top_dir = rel_path.parts[0]
                else:
                    top_dir = '(root)'

                if top_dir not in dir_stats:
                    dir_stats[top_dir] = 0
                dir_stats[top_dir] += count

        # Sort by line count
        for directory, count in sorted(dir_stats.items(), key=lambda x: x[1], reverse=True):
            print(f"  {count:6,} lines  {directory}/")

        print()


def main():
    """Scan project root and print LOC report for V2 codebase."""
    # Get project root (parent of scripts directory)
    script_dir = Path(__file__).parent
    project_root = script_dir.parent

    print(f"Scanning V2 codebase: {project_root}")
    print("(Excluding V1: src/melting/, frontend/, tests/)")
    print()

    counter = LOCCounter(project_root)
    results = counter.scan_directory()
    counter.print_results(results)


if __name__ == '__main__':
    main()
