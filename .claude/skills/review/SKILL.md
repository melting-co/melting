---
name: review
description: Use before creating a PR. Dispatches reviewer subagents (logic, quality, security, perf) in parallel against the branch diff, collects findings, and presents a summary with severity ratings.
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

Launch all 4 reviewer agents in parallel using the Agent tool. Pass each agent the list of changed files and a summary of the changes.

1. **reviewer-logic** — implementation correctness, missing edge cases, spec compliance
2. **reviewer-quality** — DRY, naming, test quality, readability, Melting anti-patterns
3. **reviewer-security** — OWASP top 10, SQL injection, auth, input validation, data exposure
4. **reviewer-perf** — N+1 queries, blocking I/O, resource leaks, missing indexes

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

Collect findings from all 4 reviewers + linters. Categorize each by severity:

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
| Logic    | 0        | 0    | 0      | 0   |
| Quality  | 0        | 0    | 0      | 0   |
| Security | 0        | 0    | 0      | 0   |
| Perf     | 0        | 0    | 0      | 0   |
| Linters  | 0        | 0    | 0      | 0   |

Verdict: Ship / Ship with caveats / Needs work
```

For Critical and High findings, list each with file:line, description, and suggested fix.

For Medium and Low, list as one-liners.

## Verdict Criteria

- **Ship** — no critical/high findings, linters clean
- **Ship with caveats** — no critical, only medium/low findings
- **Needs work** — any critical or high finding
