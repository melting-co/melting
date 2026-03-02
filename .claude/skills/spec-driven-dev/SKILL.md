---
name: spec-driven-dev
description: Spec-driven development pipeline. Use when starting any new feature, bug fix, or significant change. Produces requirements, design, and task specs before any code is written.
---

# Spec-Driven Development

STARTER_CHARACTER = 📋

When starting, announce: "📋 Using SPEC-DRIVEN-DEV skill"

All spec documents go to `specs/<issue-name>/`. Create the directory if it doesn't exist.

## Pre-check

Before starting Phase 1, check if `requirements.md` already exists in the spec folder:
- If it exists AND its Status is "Approved": Skip to Phase 2 (Design). Announce: "📋 Found Approved requirements.md — skipping to Phase 2: Design"
- Otherwise: Proceed with Phase 1 as normal. Announce: "📋 Phase 1: Requirements"

## Pipeline

```
requirements.md → design.md → tasks.md
```

Each phase produces one document. Do not advance to the next phase until the user confirms the current one.

## Naming Convention

Use lowercase, hyphenated issue names:
- `specs/issue-123-add-oauth/`
- `specs/fix-login-bug/`
- `specs/add-contact-search/`

## Phase 1 — Requirements (`requirements.md`)

Gather and document what the feature must do.

### Process

1. Ask the user to describe the feature or change
2. Research existing code that relates to the feature
3. Write `requirements.md` with the sections below
4. Present to user for confirmation before advancing

### Document Template

```markdown
# <Feature Name> — Requirements

> **Version:** 1.0
> **Date:** YYYY-MM-DD
> **Status:** Draft | Approved
> **Issue:** #123 (if applicable)

## Problem Statement

What problem does this solve? Why now?

## User Stories

- As a [role], I want [action] so that [outcome]

## Acceptance Criteria

- [ ] Criterion 1
- [ ] Criterion 2

## Constraints

Technical, timeline, or scope constraints.

## Open Questions

- Unresolved items that need answers before design
```

### Gate

Ask: "Requirements look complete. Ready to move to design?" Do not proceed until confirmed.

## Phase 2 — Design (`design.md`)

Define how the feature will be built.

### Process

1. Read `requirements.md` for context
2. Research relevant architecture (Routes → Managers → DAOs → PostgreSQL)
3. Write `design.md` with the sections below
4. Present to user for confirmation before advancing

### Document Template

```markdown
# <Feature Name> — Design

> **Version:** 1.0
> **Date:** YYYY-MM-DD
> **Status:** Draft | Approved

## Technical Approach

High-level description of the solution.

## Architecture Decisions

| Decision | Options Considered | Choice | Rationale |
|----------|-------------------|--------|-----------|
| ...      | ...               | ...    | ...       |

## Data Model

New or modified tables, columns, relationships.

## API Design

Endpoints, request/response shapes, status codes.

## Error Handling

Expected failure modes and how each is handled.

## Security Considerations

Auth, validation, data exposure risks.
```

### Gate

Ask: "Design looks complete. Ready to break this into tasks?" Do not proceed until confirmed.

## Phase 3 — Tasks (`tasks.md`)

Break the design into implementable units.

### Process

1. Read `requirements.md` and `design.md` for context
2. Decompose into tasks sized for a single coding session
3. Write `tasks.md` with the sections below
4. Present to user for confirmation

### Document Template

```markdown
# <Feature Name> — Tasks

> **Version:** 1.0
> **Date:** YYYY-MM-DD
> **Status:** Draft | Approved

## Task 1: <Short Description>

**Files to change:** `src/...`, `src/...`
**Tests:** What to test and where
**Acceptance criteria:**
- [ ] Criterion 1
- [ ] Criterion 2
**Dependencies:** None | Task N
**Notes:** Any implementation hints

## Task 2: <Short Description>

...
```

### Task Sizing Rules

- One task = one coding session
- Each task produces a working, testable increment
- If a task touches more than 5 files, split it
- If you can't describe the task in 2-3 sentences, split it

## Session History

After completing work, save session to `specs/<issue-name>/sessions/`:
- Use `/save-history` or wait for auto-save on chat close
- Sessions provide memory for future conversations on this issue

## Anti-Patterns

- **Skipping requirements**: Jumping to design without understanding the problem leads to rework
- **Over-designing**: Design should answer "how" at the level needed to write tasks, not specify every line of code
- **Mega-tasks**: A task that takes multiple sessions is too big — split it
- **Coding before tasks.md**: Writing code without a task list leads to scope drift and missed edge cases
