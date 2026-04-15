# Learnings: Pre-PR Review Triage — 2026-04-15

## What Worked
- Three parallel reviewer agents (spec, quality, security) found complementary issues — spec reviewer caught missing API fields, quality reviewer caught TOCTOU and N+1, security reviewer caught unbounded inputs
- Going through each finding with the user one-by-one surfaced design intent that automated reviews can't know (e.g., model toggle placement, credit model being non-time-based)
- Atomic `UPDATE ... WHERE status IN (valid_sources) RETURNING *` is the right pattern for state machine transitions in PostgreSQL — eliminates TOCTOU without needing explicit locks

## Mistakes Caught
- `ModelToggle` was in `ChatBar` (shown during active chat) but model is chosen at session creation — the component was in the wrong place and its value was silently dropped as a 3rd arg to `sendMessage`
- Rolling 30-day budget enforcement was built alongside credit balance enforcement, creating two parallel systems. The rolling budget was the wrong model entirely — credits are purchased and stored indefinitely
- `SetCreditsRequest` accepted negative values and had no upper bound on an admin endpoint

## New Conventions
- For state machine transitions in DAOs, use single atomic UPDATE with WHERE clause on valid source statuses, not fetch-then-update
- When a review finding involves "wrong mental model" (like rolling vs credit-based), don't just fix the code — write a focused prompt for the rework so it gets proper attention

## Pain Points
- 29 findings across 3 reviewers is a lot to triage in one session — the inline prompt handoff pattern works well for splitting across chats
- Edit tool fails if file was modified between read and edit (linter/formatter race) — scout agent reads don't count, must re-read directly before editing
- Finding descriptions can be stale after prior fix passes — always verify against actual code before deciding fix/defer
- noqa directives should use specific ruff codes (e.g., `# noqa: S608`) not free-form text — free-form text is invalid and suppresses all rules
