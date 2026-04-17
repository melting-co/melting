# Agent Chat System

The agent chat system lets users interact with Claude via the Studio UI. Built on the Anthropic Managed Agents SDK (beta).

## Architecture

```
Studio UI (React)
    │
    ├── POST /api/chat/sessions/{id}/messages   → triggers agent run
    ├── GET  /api/agents/stream                 → SSE connection (multiplexed)
    │
    ▼
AgentManager (core/agent/agent_manager.py)
    │
    ├── chat_sessions_dao     → session CRUD
    ├── chat_messages_dao     → message persistence
    ├── agent_runs_dao        → run lifecycle + token tracking
    ├── platform_credits_dao  → global credit balance
    └── users_dao             → per-user credit balance
         │
         ▼
agent_stream.py ←→ claude_managed_agent_client.py ←→ Anthropic API
    │
    ▼
agent_sse_channel (infra/agent_sse.py) → SSE to frontend
```

## Key Files

| File | Purpose |
|------|---------|
| `core/agent/agent_manager.py` | Session CRUD, run lifecycle, credit checks |
| `core/agent/agent_stream.py` | Streams Anthropic response, dispatches tools, publishes SSE events |
| `core/agent/claude_managed_agent_client.py` | Anthropic SDK wrapper — definitions, sessions, interrupt |
| `core/agent/agent_config.py` | Agent definitions, skill sync, tool configuration |
| `core/agent/tool_handlers.py` | Routes custom tool calls to MCP tools |
| `core/agent/models.py` | AgentRun, AgentRunStatus (state machine), AgentRunType |
| `infra/agent_sse.py` | Multiplexed SSE channel with broadcast fan-out |

## Run Lifecycle

```
User sends message
    → agent_manager.send_message()
        → credit check (user + platform balance)
        → create agent_run record (status: running)
        → asyncio.create_task(agent_stream.run_turn(...))

agent_stream.run_turn()
    → stream Anthropic events
    → publish SSE events (text_delta, tool_call_start, tool_result)
    → on custom tool call → tool_handlers.handle_custom_tool()
    → on completion → agent_manager._on_turn_complete()
        → persist assistant message to chat_messages
        → update token totals + cost on agent_run

Cancel flow:
    → agent_stream.mark_run_cancelled(run_id)          (adds run_id to _cancelled_runs set)
    → atomic UPDATE agent_runs SET status='cancelled' WHERE status IN (valid_sources)
    → publish SSE done{status:"cancelled"} immediately  (frontend updates UI without waiting for stream)
    → send interrupt to Anthropic MA session
    → 5-min safety timer clears the cancelled set
    → agent_stream guards all subsequent SSE publishes with `run_id not in _cancelled_runs`
      to prevent duplicate done/error events after cancellation
```

### Status State Machine

```
(new) → running → completed     (final)
                → failed        (final)
                → cancelled     (final)
                → interrupted   (final — server restart)
                → review_pending → running   (V1b review gate)
                                → cancelled  (final)
                                → interrupted (final)
```

Transitions enforced atomically via `UPDATE ... WHERE status IN (valid_sources) RETURNING *`.

## SSE Multiplexing

One SSE endpoint per user (`GET /api/agents/stream`), all active runs multiplexed on the same connection.

**Broadcast fan-out with per-connection queues:**
- Up to 5 concurrent SSE connections per user (`MAX_SUBSCRIBERS_PER_USER`), returns 429 after that
- Each connection gets its own `asyncio.Queue` via `state.add_subscriber()`
- `publish()` puts events into every queue — all connections see all events
- Handles React StrictMode double-mounts and tab reconnects without missing events

**Per-run event cache for reconnection:**
- Last 5 events cached per `run_id` (`MAX_CACHED_EVENTS_PER_RUN`)
- New connections replay cached events on open so clients catch up mid-stream
- Cache cleared on `done`/`error` events, or after 10-min TTL (`CACHED_RUN_TTL_SECONDS`)

**Event types:** `text_delta`, `tool_call_start`, `tool_result`, `usage`, `done`, `error`

The `done` event carries `status: "completed" | "cancelled"`. The `cancelled` status is published by `cancel_run()` immediately on cancellation, before the Anthropic stream terminates.

**Event payload:** Every event includes `run_id` and `session_id`. The `session_id` field enables event routing after page reloads when the client-side run-to-session mapping has been lost.

## Frontend SSE Resilience

Two context layers manage SSE on the frontend:

- **`AgentConnectionContext`** (app-level, in `SmartLayout`) — owns the `EventSource` and `subscriberRef`. Persists across page navigation within the app. Tracks `activeRuns` and `runToSession` state.
- **`AgentSessionContext`** (StudioPage-level) — subscribes to events via a stable ref-based subscriber. Manages tabs, messages, streaming refs, and run status.

### Stable subscriber

The subscriber `useEffect` depends only on `[connection.subscribe, connection.unsubscribe]` (both stable `useCallback`s). All closure variables (`getSessionForRun`, `state.tabs`, `fetchMessagesForSession`) are accessed via refs to avoid teardown on state changes. This prevents event loss during tab switches.

### Event routing with `resolveSession`

Events route via: `runSessionMapRef` (local) → `connection.runToSession` (app-level) → `event.session_id` (SSE payload fallback). The SSE payload fallback auto-registers the mapping and opens the tab, so a single event is enough to recover routing after a page reload.

### Active run recovery

`recoverActiveRuns()` queries `GET /agents/runs?status=running` to discover in-flight runs and restore state (mappings, tabs, `isRunning`). Called in two places:

1. **On mount** — handles navigating away from `/studio` and back (SSE never dropped, so `onReconnect` doesn't fire).
2. **On SSE reconnect** — handles page reloads and network interruptions.

## Credit Enforcement

Two-level credit check before every run:

1. **Per-user balance** — `users.credit_balance_cents > 0` (admin sets via `POST /api/admin/users/{id}/credits`)
2. **Platform balance** — `platform_credits.balance_cents > 0` (admin sets via `POST /api/admin/platform-credits`)

Low-balance warnings logged at `_USER_CREDIT_WARNING_CENTS = 100` and `_GLOBAL_CREDIT_WARNING_PERCENT = 10%`.

Costs tracked per-run in `agent_runs.total_cost_cents`, computed from model pricing in `agent_stream._MODEL_PRICING`.

## Anthropic Managed Agents Integration

`claude_managed_agent_client.py` wraps the Anthropic SDK (beta):

- **Startup**: creates/reuses agent definitions and environments
- **Sessions**: each chat session maps to one Anthropic MA session (`ma_session_id`)
- **Rate limits**: write ops capped at 50 RPM, read ops at 500 RPM via `InMemoryRateLimiter`
- **Environment reuse**: looks up `melting-production` by name before creating

## Concurrency

- Max 5 concurrent agent runs per user (`CONCURRENCY_LIMIT` in agent_manager)
- Enforced via `agent_runs_dao.create()` which atomically checks active run count
- Max 5 concurrent SSE connections per user (separate from run limit)
