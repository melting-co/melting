#!/usr/bin/env python3
"""
PreToolUse hook: Block writes to protected files.

Protected paths are configured in .claude/protected_files.json.
Supports exact names, glob patterns (*, **), and negation (! prefix).

Exit codes:
- 0: File is not protected (or no config)
- 2: File is protected, block the write
"""
import fnmatch
import json
import os
import sys


def load_protected_patterns():
    config_path = os.path.join('.claude', 'protected_files.json')
    if not os.path.exists(config_path):
        return None
    with open(config_path) as f:
        config = json.load(f)
    return config['protected']


def is_protected(file_path, patterns):
    """Check if a file path matches any protected pattern.

    Patterns prefixed with ! are negations — if matched, the file is explicitly allowed.
    Negation patterns are checked first.
    """
    basename = os.path.basename(file_path)

    # Check negation patterns first
    for pattern in patterns:
        if not pattern.startswith('!'):
            continue
        allow_pattern = pattern[1:]
        if fnmatch.fnmatch(basename, allow_pattern) or fnmatch.fnmatch(file_path, allow_pattern):
            return None

    # Check protection patterns
    for pattern in patterns:
        if pattern.startswith('!'):
            continue
        if fnmatch.fnmatch(basename, pattern):
            return pattern
        if fnmatch.fnmatch(file_path, pattern):
            return pattern

    return None


def main():
    input_data = json.load(sys.stdin)

    tool_name = input_data['tool_name']
    tool_input = input_data['tool_input']

    if tool_name not in ('Edit', 'Write'):
        sys.exit(0)

    file_path = tool_input['file_path']
    if not file_path:
        sys.exit(0)

    patterns = load_protected_patterns()
    if not patterns:
        sys.exit(0)

    matched_pattern = is_protected(file_path, patterns)

    if matched_pattern:
        error_msg = (
            f"FILE PROTECTION VIOLATION\n"
            f"Blocked write to protected file: {file_path}\n"
            f"Matched pattern: {matched_pattern}\n\n"
            f"Protected files are configured in .claude/protected_files.json.\n"
            f"If this write is intentional, ask the user to update the protection list."
        )
        print(error_msg, file=sys.stderr)
        sys.exit(2)

    sys.exit(0)


if __name__ == '__main__':
    main()
