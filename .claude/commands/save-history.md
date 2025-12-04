# Save Conversation History

Summarize the current conversation and save it to the `/conversations` directory.

## What This Command Does

1. Generates a lightweight summary of the current conversation
2. Saves it as a markdown file with date prefix

## Summary Format

Create a file at `conversations/YYYY-MM-DD_brief-description.md`:

```markdown
# Conversation: [Brief Description]

**Date:** YYYY-MM-DD
**Duration:** ~X messages

## Summary

[1-3 sentences describing what was accomplished]

## Key Decisions

- Decision 1
- Decision 2
- Decision 3

## Files Modified

- path/to/file1.py
- path/to/file2.md
- path/to/file3.sql

## Commands Run

- `./tests/run_tests.sh --module`
- `python scripts/run_migrations.py`

## Next Steps

- [ ] Task 1
- [ ] Task 2
- [ ] Task 3

## Notes

[Any additional context or notes for future reference]
```

## Guidelines

### What to Include

- **Summary**: High-level description of the work done
- **Key Decisions**: Architectural choices, approach decisions, trade-offs made
- **Files Modified**: List file paths only (no code snippets)
- **Commands Run**: Significant commands (tests, migrations, deployments)
- **Next Steps**: Unfinished tasks or follow-up work

### What NOT to Include

- Full code snippets (just file paths)
- Verbose debugging logs
- Intermediate failed attempts (unless relevant)
- Conversation back-and-forth details

### File Naming

Format: `YYYY-MM-DD_brief-description.md`

Examples:
- `2024-12-02_claude-commands-setup.md`
- `2024-12-02_fix-auth-session-bug.md`
- `2024-12-02_add-contacts-api.md`

Use lowercase, hyphens for spaces, keep it short (3-5 words).