# Learnings: agent-chat-native — 2026-04-14

## What Worked
- Adding `[SSE]` console logging to `useAgentSSE.ts` made it trivial to diagnose event flow issues — showed exactly what events arrived and when
- Adding warning logs with run ID and status to the "blocked send" path immediately revealed the orphaned run root cause
- In-memory `_cancelled_runs` set for cancel short-circuiting is simple and effective — no DB polling needed

## Mistakes Caught
- **Validation after side effects**: The model mismatch check ran after `agent_runs_dao.create()`, so a validation error left an orphaned "running" run. Rule: all validation must happen before any state-creating DB writes
- **SSE before DB**: Publishing the "done" SSE event before `on_turn_complete` updated the DB created a race condition. Rule: persist state changes before notifying clients
- **Frontend state defaults vs backend state**: `useState('claude-sonnet-4-6')` resets on mount but the session model is locked on the backend. Sending component state as `model_override` on every message caused silent mismatches

## New Conventions
- For operations that create state then validate further: move ALL validation before the state-creating step, or wrap in try/except with cleanup
- When a background task completes: update DB first, then notify frontend via SSE

## Pain Points
- Anthropic SDK breaking changes (new required params, method signatures changing from sync context manager to async coroutine) are not surfaced clearly — server startup swallows them as "non-fatal" warnings
- MA cloud interrupt latency means cancelled runs continue burning tokens for several seconds on builtin tools we can't control
