# Plan Feature or Refactor

Create a structured plan for implementing a feature or refactoring.

## Before You Start

Ask:
1. **What is the feature/refactor name?** (used for folder naming)
2. **What is the goal?** (1-2 sentence description)
3. **What's the scope?** (files/components affected)

## Workflow

### Step 1: Create Plan Directory

Create a dedicated folder in `plans/`:

```bash
mkdir -p plans/{feature-name}
```

Use lowercase, hyphens for spaces. Examples:
- `plans/user-authentication/`
- `plans/celery-job-queue/`
- `plans/contact-search-improvements/`

### Step 2: Create Plan File

Create `plans/{feature-name}/PLAN.md` with this template:

```markdown
# Plan: [Feature Name]

**Created:** YYYY-MM-DD
**Status:** Planning | In Progress | Complete
**Author:** [Your name or "Claude"]

## Overview

[1-3 sentences describing the feature/refactor and its purpose]

## Goals

- [ ] Goal 1
- [ ] Goal 2
- [ ] Goal 3

## Non-Goals

- Thing we're explicitly NOT doing
- Out of scope items

## Implementation Steps

### Phase 1: [Phase Name]

**Status:** Not Started | In Progress | Complete

- [ ] Step 1.1 - Description
- [ ] Step 1.2 - Description
- [ ] Step 1.3 - Description

### Phase 2: [Phase Name]

**Status:** Not Started

- [ ] Step 2.1 - Description
- [ ] Step 2.2 - Description

## Files to Modify

| File | Changes |
|------|---------|
| `path/to/file1.py` | Add new function X |
| `path/to/file2.py` | Update class Y |
| `scripts/create_database.sql` | Add new table Z |

## New Files to Create

| File | Purpose |
|------|---------|
| `src/melting/core/new/manager.py` | Business logic for X |
| `src/melting/core/dao/new_dao.py` | Data access for X |

## Questions/Decisions

- [ ] Question 1: Options A vs B?
- [ ] Question 2: How should we handle X?
- [x] Decided: Using approach Y because Z

## Dependencies

- Requires: [other features or changes]
- Blocked by: [blockers if any]

## Testing Strategy

- [ ] Module tests for new manager methods
- [ ] E2E tests for new API endpoints
- [ ] Manual testing for UI changes

## Rollback Plan

[How to revert if something goes wrong]

## Notes

[Implementation notes, learnings, issues encountered]

---

## Progress Log

### YYYY-MM-DD
- Started Phase 1
- Completed step 1.1

### YYYY-MM-DD
- Encountered issue with X, resolved by Y
```

### Step 3: Explore and Research

Before finalizing the plan:
1. Search codebase for existing patterns
2. Identify dependencies and impacts
3. Check if similar features exist to follow patterns

### Step 4: Finalize and Get Approval

1. Fill in all sections of the plan
2. Mark any open questions
3. Review with user before implementation

## Plan File Conventions

### Status Values
- **Planning** - Still designing, not yet approved
- **In Progress** - Actively being implemented
- **On Hold** - Paused for some reason
- **Complete** - Fully implemented and tested

### Checkboxes
- `[ ]` - Not started
- `[x]` - Complete
- `[-]` - Skipped/Not needed

### Date Format
Use `YYYY-MM-DD` consistently.

## Existing Plan Examples

Reference these for patterns:
- `plans/ROADMAP.md` - High-level project roadmap
- `plans/refactoring/REFACTORING-PLAN.md` - Multi-phase refactoring plan
- `plans/refactoring/ci/CI_CD_PIPELINE.md` - Infrastructure implementation plan

## After Planning

1. Get user approval on the plan
2. Create a branch for the work
3. Update plan status to "In Progress"
4. Check off steps as you complete them
5. Add notes to Progress Log
6. Update status to "Complete" when done
