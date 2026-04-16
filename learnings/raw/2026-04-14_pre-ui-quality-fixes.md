# Learnings: Pre-UI Quality Fixes — 2026-04-14

## What Worked
- Consolidating findings from two independent code reviews (architecture review + quality/security review) into a single prioritized checklist before fixing anything. Prevented duplicate work and made triage decisions explicit.
- Fixing cancel ordering (DB first, interrupt second) with the terminal status guard as the safety net. The guard was already in place from session 010 — the ordering was the missing piece.
- Atomic CTE for concurrency limit: `INSERT...SELECT WHERE count < $8` eliminates the race without advisory locks or retries. Returns NULL when limit reached, caller checks.
- Running parallel reviewer agents caught issues the architecture review missed (SSE global lock, blocking SDK calls, cost hardcoding).

## Mistakes Caught
- `asyncio.Lock` in SSE publish was unnecessary — asyncio is single-threaded, so dict operations don't race. The lock was cargo-culted from a multi-threaded pattern. Removing it simplified the code and eliminated a serialization bottleneck.
- `MagicMock` doesn't support `await` — switching to `AsyncAnthropic` required updating every test mock to `AsyncMock` for awaitable methods. The test failures were the only way to discover which methods needed updating.
- `concurrency_limit` as a required DAO param cascaded to every test file that calls `agent_runs_dao.create()`. Three files needed updates beyond the main test file.

## New Conventions
- When reordering operations for correctness (like cancel), document the safety invariant that makes it work (terminal status guard) in a code comment at the call site.
- Error messages sent to clients (SSE, API responses, DB error fields) should never contain `str(e)`. Log the full exception server-side, send a generic message to the client.
- Tool names are safe to log at INFO (useful for monitoring). Tool inputs/results go to DEBUG (may contain PII).
- When switching from sync to async SDK client, audit every call site — some may be `await`ed already, some may silently return unawaited coroutines.

## Pain Points
- The test rewrite for `test_claude_managed_agent_client.py` was substantial — the old tests used `threading.Thread` + `asyncio.run_coroutine_threadsafe` to drive sync event processing, which was completely removed. Had to rewrite the entire `_run_stream` helper and all stream tests as async.
- Mocking async generators (`async for page in client.beta.agents.list()`) requires the `return; yield` pattern to make Python recognize the function as an async generator, which is unintuitive.
