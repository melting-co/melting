# Learnings: Dev Server Script — 2026-04-18

## What Worked
- Removing `set -u` entirely rather than trying to work around it with `set +u`/`set -u` wrappers — simpler and doesn't corrupt values

## Mistakes Caught
- `set -eo pipefail` + `grep ... | head` is a trap: when grep finds no match, it returns 1, and pipefail propagates that through `set -e`. Always add `|| true` to grep pipelines used for polling/optional matching
- Branch names with `/` (e.g. `davis-cohen-3/job-lifecycle-audit`) break file paths when interpolated directly — use `${VAR//\//_}` to sanitize

## New Conventions
- Dev server scripts should use `set -eo pipefail` (no `u`) since they source `.env` files that may contain shell-unfriendly characters (bcrypt `$2b$12$`, etc.)
- Conductor runs scripts in tmux/worktree environments — don't assume tools like `cloudflared` are in PATH; guard with `command -v`

## Pain Points
- `.env` is in `.claude/protected_files.json` so the root cause (unquoted bcrypt hash) couldn't be fixed directly
