# Save Session History

Save conversation summary to `specs/{issue}/sessions/` for context in future sessions.

**When to use:** At ~70% context usage, before starting a new chat.

## Workflow

### Step 1: Identify Current Issue

1. Check current git branch:
   ```bash
   git branch --show-current
   ```

2. Find matching `specs/{branch-name}/` folder
   - If exists, use that folder
   - If no match, use `specs/_general/sessions/`

### Step 2: Determine Session Number

```bash
ls specs/{issue}/sessions/ 2>/dev/null | tail -1
```

Next session = highest number + 1 (start at 001)

### Step 3: Create Session File

Create `specs/{issue}/sessions/{NNN}_{summary}.md`:

- `{NNN}` = session number (001, 002, 003...)
- `{summary}` = 3-5 word description (lowercase, hyphens)

Example: `specs/add-oauth-login/sessions/002_implement-token-refresh.md`

### Step 4: Write Summary

```markdown
# Session: {Brief Summary}

**Date:** YYYY-MM-DD
**Branch:** {branch-name}

## Summary

[2-3 sentences: what was accomplished this session]

## Key Decisions

- Decision 1: Why we chose X over Y
- Decision 2: Approach for handling Z

## Code Changes

- Created: `src/melting/core/new_file.py`
- Modified: `src/melting/api/routes/endpoint.py`
- Deleted: `src/melting/old_file.py`

## Open Questions

- Unresolved question for next session

## Next Steps

- [ ] Task still pending
- [ ] Follow-up work needed
```

## What to Include

- High-level summary of work done
- Key architectural decisions and rationale
- File paths changed (not code snippets)
- Open questions and blockers
- Next steps for continuation

## What NOT to Include

- Full code snippets
- Verbose debugging logs
- Back-and-forth conversation details
- Intermediate failed attempts

## Loading Context in Future Sessions

At start of new session on same issue:

1. Read latest session file in `specs/{issue}/sessions/`
2. Read `specs/{issue}/requirements.md`, `design.md`, `tasks.md` if they exist
3. Continue work with full context
