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

### Step 3: Review Findings (if applicable)

If `review_findings.md` exists in the spec folder (written by `/review`):
1. Read all findings
2. For any that affect acceptance criteria, note the impact
3. Flag any open critical/high findings as blockers

### Step 4: Generate QA Report

1. Copy `specs/_templates/qa_report.md` to the spec folder (or use existing)
2. Replace placeholders: `{FEATURE_NAME}`, `{DATE}`
3. Fill in sections:

**Acceptance Criteria table:**

| # | Criterion | Status | Notes |
|---|-----------|--------|-------|
| 1 | [criterion text] | Met/Not met/Partial | [evidence or reasoning] |

**Review Findings** (if `review_findings.md` exists):
- Summarize open findings by severity and whether they block shipping

**Test Coverage:**
- Summarize unit, integration, and manual testing status

**Summary:**
- Count of met/not met/partial criteria
- Count of open review findings by severity
- Overall recommendation: **Ship** / **Ship with caveats** / **Needs work**

**Action Items:**
- List specific items for any not-met or partial criteria
- List open review findings that need resolution

### Step 5: Log QA Session

Write a session log to `${SPEC_DIR}/qa_debug_sessions/NNN_description.md` capturing:
- What was investigated and how (commands run, files checked, behavior observed)
- Key decisions made during validation
- Bugs found and fixes applied
- Open questions or items deferred

Use sequential numbering (001, 002, ...) based on existing files in the directory. This log preserves QA context across sessions — the qa_report is the verdict, the session log is the evidence.

### Step 6: Present Results

- Show the complete QA report
- Highlight any blockers (not-met criteria, critical/high review findings)
- Announce: "✅ QA report written to qa_report.md, session logged to qa_debug_sessions/"
- If all criteria met: "Recommendation: Ship"
- If issues remain: "Recommendation: Needs work — see action items"
