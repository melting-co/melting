---
name: new-issue
description: Create a new spec folder for a feature, bug fix, or task. Sets up requirements.md, design.md, tasks.md templates and sessions/ directory.
---

# New Issue

STARTER_CHARACTER = 📁

Creates a complete spec folder structure for a new issue/feature/bug.

## Usage

```
/new-issue {issue-name}
```

Examples:
- `/new-issue add-oauth-login`
- `/new-issue issue-123-fix-contact-search`
- `/new-issue refactor-job-tracking`

## What Gets Created

```
specs/{issue-name}/
├── brainstorm/
│   └── chunks/          # Ready for /brainstorm
├── requirements.md    # What we're building (from template)
├── design.md          # How we're building it (from template)
├── tasks.md           # Checklist of work (from template)
├── sessions/          # Conversation history (empty, ready for saves)
└── qa_debug_sessions/ # QA and debugging sessions (empty, ready for saves)
```

## Workflow

### Step 1: Validate Issue Name

- Must be lowercase
- Must use hyphens (no spaces or underscores)
- Should be descriptive (3-7 words)

### Step 2: Create Directory Structure

```bash
mkdir -p specs/{issue-name}/sessions
mkdir -p specs/{issue-name}/qa_debug_sessions
mkdir -p specs/{issue-name}/brainstorm/chunks
```

### Step 3: Copy Templates

Copy from `specs/_templates/`:

```bash
cp specs/_templates/requirements.md specs/{issue-name}/
cp specs/_templates/design.md specs/{issue-name}/
cp specs/_templates/tasks.md specs/{issue-name}/
```

### Step 4: Update Template Placeholders

Replace placeholders in each file:
- `{FEATURE_NAME}` → Title-cased issue name
- `{DATE}` → Today's date (YYYY-MM-DD)
- `{ISSUE_NUMBER}` → Extract from name if present (e.g., `issue-123-*`)

### Step 5: Confirm Creation

Output:

```
📁 Created spec folder: specs/{issue-name}/

Files created:
- specs/{issue-name}/requirements.md
- specs/{issue-name}/design.md
- specs/{issue-name}/tasks.md
- specs/{issue-name}/sessions/ (empty)
- specs/{issue-name}/qa_debug_sessions/ (empty)

Next steps:
1. Fill in requirements.md with problem statement and acceptance criteria
2. Use /spec-driven-dev to work through the planning pipeline
3. Sessions will auto-save to sessions/ on chat close
```

## Naming Conventions

| Pattern | Example | Use Case |
|---------|---------|----------|
| `issue-{N}-{desc}` | `issue-123-add-oauth` | Linked to GitHub issue |
| `fix-{desc}` | `fix-login-timeout` | Bug fix |
| `add-{desc}` | `add-contact-export` | New feature |
| `refactor-{desc}` | `refactor-dao-layer` | Code refactoring |
| `update-{desc}` | `update-email-templates` | Enhancement |

## Integration with Workflow

After creating the spec folder:

1. **Planning**: Use `/spec-driven-dev` to fill in requirements → design → tasks
2. **Implementation**: Work through tasks, code changes
3. **Memory**: Sessions auto-save to `specs/{issue-name}/sessions/`
4. **Resume**: Future sessions read previous session history for context

## Git Integration

Optionally create a git branch matching the issue name:

```bash
git checkout -b {issue-name}
```

This links the branch to the spec folder, making session saves automatic.
