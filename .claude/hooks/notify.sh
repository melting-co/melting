#!/bin/bash
# Notification hook: macOS desktop notification via osascript.
#
# Fires on Notification events (permission_prompt, idle_prompt, etc.)
# so you can multitask while Claude works.

INPUT=$(cat)

TITLE=$(echo "$INPUT" | python3 -c "
import sys, json
d = json.load(sys.stdin)
print(d['title'])
" 2>/dev/null || echo "Claude Code")

MESSAGE=$(echo "$INPUT" | python3 -c "
import sys, json
d = json.load(sys.stdin)
print(d.get('message') or d['body'])
" 2>/dev/null || echo "Notification")

osascript -e "display notification \"$MESSAGE\" with title \"$TITLE\"" 2>/dev/null

exit 0
