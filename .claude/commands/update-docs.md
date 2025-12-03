# Update Documentation

Update project documentation after a significant code addition or change.

## What did you add/change?

$ARGUMENTS

---

## Instructions

After a significant code change, update the relevant documentation to keep the project well-documented.

### Step 1: Identify What Changed

Analyze the recent changes to understand:
- **What was added?** (new feature, new module, new API endpoint, etc.)
- **What domain?** (jobs, companies, auth, agents, database, etc.)
- **What type?** (API, DAO, manager, utility, frontend, etc.)
- **Breaking changes?** (API changes, schema changes, config changes)

### Step 2: Determine Which Docs Need Updates

Based on the change type, identify which documentation files need updates:

| Change Type | Documentation Files to Update |
|-------------|------------------------------|
| **New API endpoint** | `README.md` (API section), `CLAUDE.md` (if new patterns) |
| **New domain/module** | `CLAUDE.md` (file structure), `README.md`, `.claude/commands/context.md` |
| **Database schema** | `scripts/create_database.sql` (comments), `CLAUDE.md` (if new patterns) |
| **New manager/DAO** | `CLAUDE.md` (architecture section if new patterns) |
| **New agent/tool** | `AGENTS.md`, `docs/` (agent-specific docs) |
| **Testing changes** | `docs/testing_guide.md`, `tests/TEST_SERVER_GUIDE.md` |
| **Security changes** | `docs/LINTING_AND_SECURITY.md`, `CLAUDE.md` (security section) |
| **Build/CI changes** | `docs/CI_PIPELINE.md`, `README.md` (setup section) |
| **New utility** | `CLAUDE.md` (if commonly used), relevant domain docs |

### Step 3: Read Current Documentation

Read the relevant documentation files to understand:
- Current structure and style
- Where the new information should go
- What existing content might need updates

**Key documentation files:**
```
README.md                          - Project overview, setup, API summary
CLAUDE.md                          - Architecture, coding principles, file structure
AGENTS.md                          - Agent architecture and rules
.claude/commands/context.md        - Context loading by task type
guides/testing_guide.md              - Testing patterns and examples
docs/LINTING_AND_SECURITY.md       - Security tools and rules
docs/CI_PIPELINE.md                - CI/CD configuration
docs/scraping_architecture.md      - Scraping system docs
```

### Step 4: Update Documentation

For each file that needs updates:

#### README.md Updates
- Add new features to feature list
- Add new API endpoints to API section
- Update setup instructions if dependencies changed
- Add new environment variables if required

#### CLAUDE.md Updates
- Update file structure diagram if new directories/files added
- Add new patterns to relevant architecture section
- Add new rules if introducing new conventions
- Update domain descriptions if scope changed

#### .claude/commands/context.md Updates
- Add new files to relevant task type sections
- Add new key reminders for new patterns
- Update quick reference table if needed

#### Domain-Specific Docs
- Create new doc file if major new feature
- Update existing docs with new functionality

### Step 5: Verify Consistency

After updates, verify:
- [ ] File paths in docs match actual codebase
- [ ] Code examples are accurate
- [ ] No contradictions between different docs
- [ ] New patterns are documented where Claude will see them

---

## Documentation Templates

### New API Endpoint (for README.md)

```markdown
### {Endpoint Name}

**{METHOD}** `{/api/path}`

{Brief description}

**Request:**
\`\`\`json
{request body example}
\`\`\`

**Response:**
\`\`\`json
{
  "status": "success",
  "data": {...}
}
\`\`\`
```

### New Module (for CLAUDE.md file structure)

```markdown
├── {module_name}/           # {emoji} {Brief description}
│   ├── __init__.py
│   ├── {module}_manager.py  # Business logic
│   └── ...
```

### New Context Section (for context.md)

```markdown
### {Task Type}
{Description of when to use this context}

**Read these files:**
- `{file1}` - {why}
- `{file2}` - {why}

**Key reminders:**
- {reminder 1}
- {reminder 2}
```

---

## Checklist

Before finishing, verify:

- [ ] **README.md** - Updated if user-facing features changed
- [ ] **CLAUDE.md** - Updated if architecture/patterns changed
- [ ] **context.md** - Updated if new files should be loaded for context
- [ ] **Domain docs** - Updated/created for significant new features
- [ ] **Code examples** - All examples are accurate and tested
- [ ] **File paths** - All referenced paths exist

---

## Quick Reference

| I added... | Update these docs |
|------------|-------------------|
| New API endpoint | README.md |
| New database table | CLAUDE.md (file structure), create_database.sql comments |
| New manager | CLAUDE.md (file structure) |
| New domain (jobs, contacts, etc.) | CLAUDE.md, README.md, context.md |
| New agent tool | AGENTS.md |
| New test patterns | docs/testing_guide.md |
| New linter/security rule | docs/LINTING_AND_SECURITY.md |
| New environment variable | README.md (setup section) |
| New Claude command | Just create the .md file in .claude/commands/ |
| New Claude hook | .claude/settings.json, optionally CLAUDE.md |
