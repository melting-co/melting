# Learnings: Credit Review Hardening — 2026-04-15

## What Worked
- Reviewing all issues systematically before fixing — identified that 4 of 8 needed no action
- Single JOIN query replacing two sequential DAO calls — simpler code, fewer imports, one round trip

## Mistakes Caught
- DAO methods raising ValidationException inside `_execute_query` — gets wrapped into SystemOperationException, making the specific error uncatchable by callers. The fix was recognizing the guards were dead code (auth guarantees user existence), not converting to Optional.
- Python banker's rounding: `int(round(350.5))` is 350, not 351. Use whole numbers in test assertions for cent values.

## New Conventions
- DAOs should not enforce business rules (like user existence) — that's the manager's job. DAOs are pure data access.
- When auth middleware guarantees a precondition (user exists), don't re-check it in every downstream method.

## Pain Points
- `_execute_query` swallowing all exceptions into SystemOperationException makes it hard to test expected error cases at the DAO level. Need a broader fix or pattern for this.
