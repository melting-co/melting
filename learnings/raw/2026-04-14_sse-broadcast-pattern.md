# Learnings: SSE Broadcast Pattern — 2026-04-14

## What Worked
- Broadcast fan-out pattern for SSE: each connection gets its own asyncio.Queue, publish fans out to all. Eliminated event loss from competing readers.
- Using `marked` for lightweight streaming markdown — fast enough for rAF loop, renders bold/lists/tables without React re-renders.
- Adding structured logging at each SSE layer (useAgentSSE → AgentConnectionContext → AgentSessionContext) made the pipeline visible end-to-end and immediately pinpointed where events were being lost.

## Mistakes Caught
- Single asyncio.Queue shared across multiple SSE connections (React StrictMode double-mount) caused ~50% event loss. Events were consumed by whichever generator read first — the "wrong" connection's events disappeared silently.
- First fix attempt (replacing `state.queue` on new connection) didn't work because generators accessed `state.queue` dynamically, so both still competed for the same replacement queue. Needed local queue references per connection (broadcast pattern).

## New Conventions
- SSE channels should use broadcast/subscriber pattern, never a single shared queue — multiple consumers are always possible (StrictMode, reconnects, multi-tab).
- When debugging SSE pipelines, add logging at every layer temporarily, then clean it all up before committing. The three-layer approach (hook → connection context → session context) made the problem obvious in one test.

## Pain Points
- The Managed Agents SDK does not provide token-level streaming — `agent.message` delivers complete text blocks. This limits how "live" the streaming text feels. Text appears in chunks between tool calls rather than character-by-character.
- Browser EventSource provides no useful error information in `onerror` — just fires with no details about why the connection dropped.
