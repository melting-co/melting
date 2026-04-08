#!/usr/bin/env python3
"""
PostToolUse hook (async): Append tool usage to a session audit log.

Logs tool name, file path (if applicable), and timestamp in JSONL format.
Log is spec-anchored: specs/{issue}/sessions/audit_{ppid}.jsonl

Uses parent PID as session identifier — stable within a conversation,
changes between conversations.

If no active spec is set, the hook is a no-op.

Exit codes:
- 0: Always (logging should never block)
"""
import json
import os
import sys
from datetime import datetime, timezone


def get_log_path():
    active_spec_path = os.path.join('.claude', 'active_spec')
    if not os.path.exists(active_spec_path):
        return None

    with open(active_spec_path) as f:
        spec_dir = f.read().strip()

    sessions_dir = os.path.join(spec_dir, 'sessions')
    if not os.path.isdir(sessions_dir):
        return None

    session_id = str(os.getppid())
    return os.path.join(sessions_dir, f'audit_{session_id}.jsonl')


def main():
    input_data = json.load(sys.stdin)

    log_path = get_log_path()
    if not log_path:
        sys.exit(0)

    tool_name = input_data['tool_name']
    tool_input = input_data['tool_input']

    entry = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'tool': tool_name,
    }

    file_path = tool_input.get('file_path')  # noqa
    if file_path:
        entry['file'] = file_path

    command = tool_input.get('command')  # noqa
    if command:
        entry['command'] = command[:200]

    pattern = tool_input.get('pattern')  # noqa
    if pattern:
        entry['pattern'] = pattern

    with open(log_path, 'a') as f:
        f.write(json.dumps(entry) + '\n')

    sys.exit(0)


if __name__ == '__main__':
    main()
