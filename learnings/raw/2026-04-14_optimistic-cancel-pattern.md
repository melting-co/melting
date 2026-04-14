# Learnings: Optimistic Cancel Pattern — 2026-04-14

## What Worked
- Optimistic UI for cancel: clear frontend state immediately, fire backend cancel in background, suppress the later SSE event. The SSE round-trip through Anthropic adds 2-5s latency that users shouldn't have to wait for.
- Using a `cancelledRunsRef` Set to track locally-cancelled runs and skip their SSE events prevents duplicate/confusing error messages.

## Mistakes Caught
- `row_to_dict` already converts `date` → ISO string, so calling `.isoformat()` again in tool code is a double-serialization bug. Any field going through `row_to_dict` is already serialized — don't re-serialize in the tool layer.

## New Conventions
- When cancelling async operations that have SSE event streams, always implement the optimistic pattern: update UI → fire cancel → suppress trailing events. Don't make the user wait for the backend round-trip.
- Tool code (MCP tools) should not call `.isoformat()` on DAO results — `row_to_dict` already handles serialization.
