# Agent Module

Chat system built on the [Anthropic Managed Agents SDK](https://docs.anthropic.com/en/docs/agents-and-tools/managed-agents) (beta). Users interact with Claude agents via the Studio UI — agents run in Anthropic's cloud infrastructure and can call MCP tools to search companies, track jobs, send outreach, etc.

## Cloud Managed Agents

Agents run **in Anthropic's cloud**, not locally. The Managed Agents API handles the agent loop (tool calls, retries, context management) server-side. Our backend is a thin orchestration layer:

1. **Agent definitions** — registered with Anthropic at startup, one per model (Sonnet, Haiku). Each definition bundles the system prompt, custom tools, builtin tools, and skills.
2. **Environments** — a shared `melting-production` cloud environment (reused by name, not recreated).
3. **Sessions** — each `chat_session` maps 1:1 to an Anthropic MA session (`ma_session_id`). The session persists conversation history on Anthropic's side.
4. **Streaming** — we open a streaming connection to the MA session, receive events (text, tool calls), handle custom tools locally, and relay results back.

```
Our backend                              Anthropic Cloud
───────────                              ───────────────
send user message  ──────────────────►  MA Session receives message
                                        Agent loop runs (Claude model)
open event stream  ◄─────────────────   Streams: text_delta, tool_use
handle custom tool ──────────────────►  Returns tool_result
                   ◄─────────────────   More streaming, or session idle (done)
```

The agent doesn't run in our process — we're streaming events from Anthropic's infrastructure and handling tool calls as they come in.

### Rate Limits

Anthropic MA API limits, capped below the max to leave headroom:

| Operation | Anthropic Limit | Our Cap |
|-----------|----------------|---------|
| Write (create session, send event) | 60 RPM | 50 RPM |
| Read (stream, list) | 600 RPM | 500 RPM |

Enforced via `InMemoryRateLimiter` in `claude_managed_agent_client.py`.

## Skills

Skills are multi-file prompt packages synced to Anthropic at startup. They live in `mcp_server/skills/` — each is a directory with a `SKILL.md` entry point:

```
mcp_server/skills/
├── melting-apply/          # Auto-apply to jobs
├── melting-daily-routine/  # Daily job search workflow
├── melting-discover/       # Company/job discovery
├── melting-hunt/           # Targeted job hunting
├── melting-linkedin-outreach/  # LinkedIn connect campaigns
├── melting-onboarding/     # New user setup
├── melting-outreach/       # Email outreach sequences
├── melting-research/       # Company research
├── melting-signals/        # Signal monitoring
└── melting-tools-guide/    # Tool usage reference
```

`_sync_skills()` in `agent_config.py` handles the sync:
- Looks up existing skills by `display_title`
- If found → creates a new version (updates in place)
- If not found → creates the skill
- Skills are attached to agent definitions so the agent can invoke them during conversations
- Sync failure is non-fatal (logs warning, continues)

## Tools

Agents get three categories of tools:

### 1. Custom Tools (MCP)

All ~60 MCP tools from `mcp_server/tools/` are extracted at startup via `get_custom_tools()`. Tool schemas are pulled from FastMCP, `$ref` pointers are resolved (Anthropic doesn't support them), and admin-only tools are excluded (`EXCLUDED_TOOLS`).

When the agent calls a custom tool, `tool_handlers.py` routes it:
- `TOOL_DISPATCH` dict for tools needing custom logic (currently empty)
- Generic MCP fallback calls the tool function directly, injecting `user_id`
- Results truncated at 50KB, errors sanitized to generic message

### 2. Builtin Tools (Anthropic)

Enabled via `get_builtin_tools_config()`:
- `web_search` — Claude searches the web
- `web_fetch` — Claude fetches web pages
- `read` — Claude reads files

These run in Anthropic's cloud, not our backend.

### 3. Skills

Attached to agent definitions (see Skills section above). The agent can invoke them as multi-step workflows during conversation.

## Files

| File | Purpose |
|------|---------|
| `agent_manager.py` | Session CRUD, run lifecycle, credit checks, turn callbacks |
| `agent_stream.py` | Streams Anthropic response, dispatches custom tools, publishes SSE |
| `claude_managed_agent_client.py` | Anthropic SDK wrapper — definitions, sessions, environments, interrupt |
| `agent_config.py` | Agent definitions, skill sync, tool extraction, system prompt |
| `tool_handlers.py` | Routes custom tool calls to MCP tools, sanitizes errors |
| `models.py` | `AgentRun`, `AgentRunStatus` (state machine), `AgentRunType` |

## Run Lifecycle

```
User sends message
    → agent_manager.send_message()
        → credit check (user balance + platform balance)
        → create agent_run record (status: running)
        → asyncio.create_task(agent_stream.run_turn(...))

agent_stream.run_turn()
    → open streaming session via claude_managed_agent_client
    → for each event:
        text_delta     → publish SSE
        tool_use       → publish SSE + handle_custom_tool()
        tool_result    → publish SSE
        session idle   → agent_manager._on_turn_complete()
    → if run_id in _cancelled_runs → stop processing

agent_manager._on_turn_complete()
    → persist assistant message to chat_messages
    → update token totals + cost on agent_run
    → publish SSE "done" event
```

## Status State Machine

```
(new) → running → completed      (final)
                → failed         (final)
                → cancelled      (final)
                → interrupted    (final — server restart)
                → review_pending → running    (V1b review gate)
                                → cancelled   (final)
                                → interrupted  (final)
```

Transitions enforced atomically: `UPDATE agent_runs SET status = $new WHERE status IN (valid_sources) RETURNING *`.

## Cancellation

1. `agent_stream.mark_run_cancelled(run_id)` — adds to in-memory set, checked each stream iteration
2. `agent_runs_dao.update_status(run_id, "cancelled")` — atomic DB update
3. `claude_managed_agent_client.send_interrupt(ma_session_id)` — tells Anthropic to stop
4. `loop.call_later(300, discard_cancelled_run, run_id)` — safety timer cleans up the set

## Credit Enforcement

Two checks before every run:

1. **Per-user**: `users.credit_balance_cents > 0` (admin sets via `/api/admin/users/{id}/credits`)
2. **Platform**: `platform_credits.balance_cents > 0` (admin sets via `/api/admin/platform-credits`)

Costs per run computed from `_MODEL_PRICING` in `agent_stream.py`:

| Model | Input ($/M tokens) | Output ($/M tokens) |
|-------|---------------------|----------------------|
| claude-sonnet-4-6 | $3.00 | $15.00 |
| claude-haiku-4-5 | $0.80 | $4.00 |

## Concurrency

| Limit | Value | Enforced by |
|-------|-------|-------------|
| Concurrent runs per user | 5 | `agent_runs_dao.create()` atomic check |
| SSE connections per user | 5 | `agent_sse_channel.create_response()` |

## Related Files

| File | Relationship |
|------|-------------|
| `infra/agent_sse.py` | Multiplexed SSE — broadcast fan-out to per-connection queues |
| `dao/agent_runs_dao.py` | Run CRUD, atomic status transitions, token updates |
| `dao/chat_sessions_dao.py` | Session CRUD |
| `dao/chat_messages_dao.py` | Message persistence |
| `dao/platform_credits_dao.py` | Global credit balance (single-row table) |
| `api/routes/agents.py` | Run list, cancel, SSE stream endpoint |
| `api/routes/chat.py` | Session CRUD, send message endpoint |
