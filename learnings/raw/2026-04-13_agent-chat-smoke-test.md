# Learnings: web-agent-chat — 2026-04-13

## What Worked
- Running the full smoke test script end-to-end caught 6 real bugs that unit tests missed
- Fix-test-restart cycle was fast — each bug took ~5 minutes to diagnose and fix
- The `[Agent]` log prefix makes agent interactions easy to grep in server logs

## Mistakes Caught
- Anthropic Managed Agents API rejects `$ref` in tool schemas — Pydantic models with nested types (like `FormFieldValue` in `fill_form_fields`) generate `$ref`/`$defs` that must be inlined
- `asyncio.get_event_loop()` fails in Python 3.12 thread pool threads — must capture loop before `asyncio.to_thread()`
- MA SDK field is `custom_tool_use_id`, not `tool_use_id` — check SDK type definitions, don't guess field names
- `session.status_idle` has two meanings: `end_turn` (done) and `requires_action` (waiting for tool results) — must check `stop_reason.type`

## New Conventions
- Always check Anthropic SDK type definitions (in `venv/.../anthropic/types/beta/sessions/`) when building event payloads — field names are not always intuitive
- Agent interactions should be logged with `[Agent]` prefix for easy filtering

## Pain Points
- The MA SDK event flow (idle with requires_action → send tool result → running → idle with end_turn) is not well documented — had to reverse-engineer from SDK types
- Cookie name (`session_id` not `session`) wasn't obvious from the test script — auth middleware details matter
