# Learnings: Agent Backend Async Rewrite — 2026-04-14

## What Worked
- Full async rewrite of streaming code was cleaner than wrapping sync in `to_thread` — eliminated 3 bridging abstractions (`call_async`, `publish_sse` wrapper, `run_coroutine_threadsafe`)
- Atomic SQL pattern `INSERT ... WHERE (SELECT COUNT(*)) < $limit` cleanly solves race conditions in limit checks without advisory locks
- Removing asyncio.Lock for single-threaded event loop code — dict operations are safe, the lock was unnecessary overhead on hot path

## Mistakes Caught
- DAO raising business exceptions breaks convention — DAOs should return None/empty, managers interpret and raise
- Cancel flow should be DB-first (set terminal state) then best-effort SDK call, not the reverse. The terminal status guard already handles race conditions.

## New Conventions
- When the Anthropic SDK offers async (`AsyncAnthropic`), use it. Don't wrap sync SDK in threads.
- For concurrency limits with check-then-act patterns, push the atomicity into the SQL layer

## Pain Points
- Anthropic SDK has both sync and async clients but documentation doesn't make the beta API async surface obvious — had to introspect the client to confirm `stream` was available on `AsyncAnthropic`
