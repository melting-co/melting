# Learnings: Credit Balance Tracking — 2026-04-15

## What Worked
- Planning before code: the 5-task plan with dependency ordering kept implementation clean
- Parallel subagents for frontend tasks 4 and 5 saved significant time
- Three-reviewer dispatch (spec, quality, security) caught real bugs: cancelled-run deduction skip, misleading naming, Decimal serialization

## Mistakes Caught
- Migration had redundant UPDATE that would re-grant credits to exhausted users — caught by user before deployment
- `adjust_credits` naming implied delta but set absolute value — caught by quality reviewer, renamed to `set_credit_balance`
- Credit deduction skipped on cancelled runs (terminal-status early return) — caught by spec reviewer
- Raw Decimal from SUM() not JSON-serializable — caught by spec reviewer, fixed with ROUND()::INTEGER in SQL
- Route tried to import DAO directly — caught by pre-commit layer boundary hook

## New Conventions
- Cross-domain joins for admin dashboards go in `admin_dao`, not in domain-specific DAOs
- When a callback fires for both normal and terminal paths (like `_on_turn_complete`), ensure side effects (like credit deduction) run in both branches
- Name DAO methods for what they DO (set_credit_balance) not what the caller WANTS (adjust_credits)

## Pain Points
- Pre-commit comment hook flagged existing section divider comments that were part of the surrounding context, not newly added
