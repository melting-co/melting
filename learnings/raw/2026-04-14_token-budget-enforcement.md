# Learnings: token-budget-enforcement — 2026-04-14

## What Worked
- Following the existing `BaseUsageTracker` pattern (Apollo tracker as template) made the implementation fast — same structure, just different quota logic
- Manual testing by flipping `is_admin` and inserting fake `api_usage` records caught the calendar-month issue immediately
- Dual-writing cost to `api_usage` alongside existing `agent_runs` recording keeps all service budget tracking unified

## Mistakes Caught
- Calendar month reset is unfair for mid-month signups — caught during manual testing when the error message said "resets May 1". Switched to rolling 30-day window with custom DAO queries

## New Conventions
- Rolling window queries: `get_user_rolling_usage` and `get_rolling_usage` in `api_usage_dao.py` use `NOW() - interval` pattern. Available for any service tracker that wants rolling windows instead of calendar periods

## Pain Points
- `BaseUsageTracker` only supports calendar-based periods (`day`/`month`). Had to bypass base class methods and query the DAO directly for rolling window. Could consider adding a `rolling` period to the base class if more trackers need it
