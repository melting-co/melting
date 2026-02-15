# Claude Code Practices

How we use Claude Code for development on Melting.

## Overview

We use [Claude Code](https://claude.com/claude-code) as our primary AI coding assistant. Our setup includes:

- **CLAUDE.md** - Architecture overview and coding standards
- **agent_docs/** - Quick reference documentation
- **.claude/skills/** - Reusable workflows for common tasks
- **.claude/hooks/** - Automated code quality checks
- **specs/** - Feature specifications and session history

## Key Files

### CLAUDE.md

The main instruction file. Contains:
- Architecture overview
- Key systems and their locations
- Core principles (fail fast, no exception swallowing, etc.)
- Anti-patterns (blocked by hooks)
- Quick reference for skills and commands

### agent_docs/

Concise reference docs for the AI agent:

| Document | Purpose |
|----------|---------|
| `index.md` | Starting point, links to other docs |
| `architecture.md` | System architecture |
| `backend-patterns.md` | API and manager patterns |
| `database.md` | Database schema and conventions |
| `api.md` | API endpoints reference |
| `testing.md` | Testing patterns |
| `mcp-extension.md` | MCP server and Chrome extension |
| `moving_pieces.md` | System components and interactions |

## Skills

Skills are reusable workflows invoked with `/skill-name`. Located in `.claude/skills/`.

### Development Workflow

| Skill | When to Use |
|-------|-------------|
| `/new-issue {name}` | Starting new work - creates spec folder |
| `/spec-driven-dev` | Planning a feature - requirements → design → tasks |
| `/tdd` | Writing code - test-driven development process |
| `/fix` | Debugging - investigate and fix specific bugs |
| `/debugging` | General debugging - check logs, trace errors |

### Domain-Specific

| Skill | When to Use |
|-------|-------------|
| `/migrations` | Database schema changes |
| `/database-changes` | Full schema change workflow |
| `/dao-patterns` | Writing DAOs and database queries |
| `/api-endpoints` | Creating FastAPI routes |
| `/exception-handling` | Choosing which exception to use |
| `/scraper-service` | Working on the scraper microservice |
| `/gcp-debugging` | Debugging Cloud Run / Cloud SQL issues |

### Code Quality

| Skill | When to Use |
|-------|-------------|
| `/code-quality` | Code quality anti-patterns |
| `/refactoring` | Refactoring techniques |
| `/review` | Multi-perspective code review |

### Session Management

| Skill | When to Use |
|-------|-------------|
| `/save-history` | Save session summary at ~70% context |
| `/progress-logging` | Log session progress |
| `/update-docs` | Update documentation after code changes |

## Hooks

Hooks are automated checks that run on tool calls. Located in `.claude/hooks/`.

### Current Hooks

| Hook | Triggered On | Purpose |
|------|--------------|---------|
| `check_dao_access.py` | File writes | Prevents routes from importing DAOs directly |
| `check_verbose_comments.py` | File writes | Flags unnecessarily verbose comments |

### How Hooks Work

1. Claude Code calls a tool (e.g., Write file)
2. Hook script runs and inspects the change
3. If check fails, hook outputs a message
4. Claude Code sees the message and can adjust

## Specs Directory

Feature specifications and session history:

```
specs/
└── {issue-name}/
    ├── requirements.md      # What we're building
    ├── design.md           # How we'll build it
    ├── tasks.md            # Task breakdown
    └── sessions/           # Session summaries
        ├── 001_initial_planning.md
        ├── 002_implementation.md
        └── ...
```

**Important:** `specs/` is in `.gitignore` - session history shouldn't be committed.

## Workflow Example

### Starting New Work

```
1. /new-issue user-auth-improvements
   → Creates specs/user-auth-improvements/ with templates

2. /spec-driven-dev
   → Guides through requirements → design → tasks

3. /tdd
   → Test-driven development for implementation

4. /save-history (at ~70% context)
   → Saves session summary to specs/{issue}/sessions/

5. /review
   → Multi-perspective code review before PR
```

### Debugging

```
1. /debugging
   → Check logs, identify error patterns

2. /fix
   → Investigate and fix the specific bug

3. /tdd
   → Write regression test, then fix
```

## Best Practices

### Reading Existing Code

Before modifying:
1. Read the file first
2. Understand existing patterns
3. Check related files (tests, docs)

### Writing Code

1. Follow existing patterns in the codebase
2. Use appropriate skill for the task type
3. Write tests before implementation (`/tdd`)
4. Keep changes minimal and focused

### Session Management

1. Use `/save-history` at ~70% context to preserve work
2. Start new sessions by reading the last session summary
3. Use `/progress-logging` to track decisions and open questions

### Documentation

1. Reference `agent_docs/` for quick info
2. Reference `docs/` for detailed documentation
3. Use `/update-docs` after significant changes

## Anti-Patterns

These are blocked by hooks or flagged for review:

```python
# Routes importing DAOs directly
from melting.core.dao.companies_dao import companies_dao  # ❌

# Use manager instead
from melting.core.company_manager import company_manager  # ✓
```

```python
# Fallback defaults
value = config.get('key', 'default')  # ❌

# Fail if missing
value = config['key']  # ✓
```

```python
# Exception swallowing
except Exception:
    pass  # ❌

# Convert to SystemOperationException
except Exception as e:
    raise SystemOperationException(...) from e  # ✓
```

```python
# SQL injection
f"SELECT * FROM users WHERE id = '{user_id}'"  # ❌

# Use parameterized queries
"SELECT * FROM users WHERE id = $1", user_id  # ✓
```

## Troubleshooting

### Hook Not Running

Check `.claude/settings.json` has hooks configured:

```json
{
  "hooks": {
    "Write": ["python .claude/hooks/check_dao_access.py", "..."]
  }
}
```

### Skill Not Found

Skills must be in `.claude/skills/` with proper metadata:

```yaml
---
name: skill-name
description: What this skill does
user_invocable: true  # If users can invoke with /skill-name
---
```

### Context Limit

Use `/save-history` to save progress before hitting context limits. Resume by reading the session summary.
