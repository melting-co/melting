---
name: review
description: Use before creating a PR or mid-implementation for a conformance check. Dispatches reviewer subagents (spec, quality, security) in parallel against the branch diff, collects findings, and presents a summary with severity ratings.
---

# Code Review

STARTER_CHARACTER = 🔎

When starting, announce: "🔎 Using REVIEW skill — Dispatching reviewer agents"

## Step 1: Determine Review Scope

Ask: **What should I review?** (or infer from context)

Options:
- All changes on current branch vs main: `git diff main...HEAD --name-only`
- Specific files (user provides paths)
- All uncommitted changes: `git diff --name-only`

Get the list of changed files and a summary of what changed.

## Step 2: Dispatch Reviewer Agents

Launch all 3 reviewer agents in parallel using the Agent tool. Pass each agent the list of changed files and a summary of the changes.

1. **reviewer-spec** — spec conformance: acceptance criteria coverage, scope creep, API contract drift, design divergence, layer violations
2. **reviewer-quality** — code health: DRY, naming, readability, Melting anti-patterns, N+1 queries, blocking I/O, resource leaks, performance
3. **reviewer-security** — OWASP top 10, SQL injection, auth, input validation, data exposure

## Step 3: Run Linters

While reviewers run, execute automated checks:

```bash
source venv/bin/activate
ruff check src/
python scripts/linting/lint_dao_usage.py
python scripts/linting/lint_sql_injection.py
python scripts/linting/lint_claude_principles.py
```

## Step 4: Collect & Categorize Findings

Collect findings from all 3 reviewers + linters. Categorize each by severity:

| Severity | Meaning |
|----------|---------|
| **Critical** | Must fix before merge — security holes, data loss, broken functionality |
| **High** | Should fix — layer violations, missing error handling, N+1 queries |
| **Medium** | Improve — naming, readability, minor anti-patterns |
| **Low** | Nice to have — style, minor optimizations |

## Step 5: Present Summary

Show in conversation:

```
🔎 Review complete — {N} files reviewed

| Reviewer | Critical | High | Medium | Low |
|----------|----------|------|--------|-----|
| Spec     | 0        | 0    | 0      | 0   |
| Quality  | 0        | 0    | 0      | 0   |
| Security | 0        | 0    | 0      | 0   |
| Linters  | 0        | 0    | 0      | 0   |

Verdict: Ship / Ship with caveats / Needs work
```

For Critical and High findings, list each with file:line, description, and suggested fix.

For Medium and Low, list as one-liners.

## Step 6: Save Findings to Spec Folder

> **Locate active spec:** Read `.claude/references/locate-spec.md` for the standard pattern. Sets `${SPEC_DIR}` based on current branch.

If a spec folder exists, write findings to `${SPEC_DIR}/review_findings.md`:

```markdown
# Review Findings

**Date:** {DATE}
**Branch:** {branch}
**Files reviewed:** {N}
**Verdict:** {Ship / Ship with caveats / Needs work}

## Critical
- {description} — {file:line}

## High
- {description} — {file:line}

## Medium
- {description} — {file:line}

## Low
- {description} — {file:line}
```

Skip empty severity sections. This file is read by `/qa` and `spec-loader` for context.

## Step 7: Update Docs

Run `/update-docs` to sync `agent_docs/`, `CLAUDE.md`, and `README.md` with any code changes on the branch. Skip this step if running `/review` mid-implementation (not pre-PR).

## Verdict Criteria

- **Ship** — no critical/high findings, linters clean
- **Ship with caveats** — no critical, only medium/low findings
- **Needs work** — any critical or high finding
