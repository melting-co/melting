---
name: qa
description: Post-implementation validation against acceptance criteria. Use after implementation is complete to verify the work meets requirements.
---

# QA

STARTER_CHARACTER = ✅

When starting, announce: "✅ Using QA skill — Validating implementation against requirements"

## Dependency Check

### Locate Active Spec

> **Locate active spec:** Read `.claude/references/locate-spec.md` for the standard pattern. Sets `${SPEC_DIR}` based on current branch.

Before anything else, verify requirements exist:
- Check for `requirements.md` in `${SPEC_DIR}`
- Verify it contains an **Acceptance Criteria** section with at least one criterion
- If missing: **STOP** and tell the user: "No requirements.md with acceptance criteria found."

## Process

### Step 1: Read Acceptance Criteria

1. Read `requirements.md`
2. Extract all acceptance criteria items
3. Number them for reference

### Step 2: Walk Through Each Criterion

For each acceptance criterion:
1. Present the criterion to the user
2. Investigate: check code, tests, or behavior as relevant
3. User/agent marks status:
   - **Met**: criterion is fully satisfied
   - **Not met**: criterion is not satisfied
   - **Partial**: criterion is partially satisfied
4. Note evidence or reasoning for the assessment

### Step 3: Review Deviations (if applicable)

If `deviations.md` exists in the spec folder:
1. Read all deviation entries
2. For each deviation:
   - Assess impact on acceptance criteria
   - Flag which deviations need spec updates
   - Note whether the deviation was justified

### Step 4: Generate QA Report

1. Copy `specs/_templates/qa_report.md` to the spec folder (or use existing)
2. Replace placeholders: `{FEATURE_NAME}`, `{DATE}`
3. Fill in sections:

**Acceptance Criteria table:**

| # | Criterion | Status | Notes |
|---|-----------|--------|-------|
| 1 | [criterion text] | Met/Not met/Partial | [evidence or reasoning] |

**Deviations Review table** (if deviations exist):

| ID | Description | Impact | Action |
|----|-------------|--------|--------|
| DEV-001 | [description] | [low/medium/high] | [spec update needed / no action / needs fix] |

**Test Coverage:**
- Summarize unit, integration, and manual testing status

**Summary:**
- Count of met/not met/partial criteria
- Count of deviations and their severity
- Overall recommendation: **Ship** / **Ship with caveats** / **Needs work**

**Action Items:**
- List specific items for any not-met or partial criteria
- List spec updates needed from deviations

### Step 5: Present Results

- Show the complete QA report
- Highlight any blockers (not-met criteria, high-impact deviations)
- Announce: "✅ QA report written to qa_report.md"
- If all criteria met: "Recommendation: Ship"
- If issues remain: "Recommendation: Needs work — see action items"
