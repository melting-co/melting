# Learnings: agent-chat-native refactoring — 2026-04-14

## What Worked
- Extracting stream processing into its own file made the concern separation immediately visible — `claude_managed_agent_client.py` went from 330 lines to 55
- Removing `model_override` entirely (not just ignoring it) eliminated an entire bug class — no more orphaned runs from model mismatch, no more defensive validation
- Investigating the orphaned run by tracing DB state + server logs to exact cause (shutdown mid-stream, not API failure)

## Mistakes Caught
- `recover_on_startup` was inside the same try block as Anthropic SDK init — if SDK init failed, DB cleanup never ran. Defensive code that isn't defensive.
- Assumed orphaned run was caused by Anthropic API issue. Actual cause: server killed during active stream. Root cause analysis matters — the fix needed was graceful shutdown, not better startup recovery.

## New Conventions
- **Shutdown cleanup**: Any system that creates "active" state in the DB (running runs, pending jobs) should clean it up in both the shutdown handler AND the startup handler
- **Validate before mutate**: All validation must happen before state-creating DB writes. Never create a run then validate — orphaned state on failure.
- **Remove, don't ignore**: When a parameter is no longer needed, delete it from the API contract entirely. Keeping it "for backward compat" just invites future bugs.

## Pain Points
- Cancelled runs don't track token costs at the run level — the data is on chat_messages but not aggregated. Will make usage budgeting harder if not fixed.
- Multi-tenant token budget enforcement is unaddressed — no way to cap spending per user.
