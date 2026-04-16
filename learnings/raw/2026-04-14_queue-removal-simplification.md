# Learnings: Queue Removal Simplification — 2026-04-14

## What Worked
- Parallel reviewer subagents (quality, security, test coverage) gave comprehensive branch-level review in ~80s total. Quality reviewer caught exception swallowing patterns, security caught the IDOR on deactivate_job, test coverage scout mapped exact gaps.
- Removing the queue system (-310 lines) instead of fixing/testing it. The queue added complexity for a feature nobody was using yet. Simple rejection is easier to reason about and test.

## Mistakes Caught
- `scraper_client.py` 404 handler was accessing `data["message"]` but FastAPI returns `{"detail": ...}`. The old code fell through to a generic catch-all that masked the real error. Both 404 and non-200 branches now use the same `response.json()["detail"]` pattern.
- `except Exception: pass` in scraper_client when parsing error JSON — violated project's no-exception-swallowing rule. Replaced with `except (ValueError, KeyError): raise SystemOperationException(...)`.
- SSE unit tests were testing the old single-queue API (`state.queue`) instead of the broadcast subscriber API (`state.add_subscriber()`). Tests must be updated when the API changes, not just the implementation.

## New Conventions
- When two code paths handle the same concept differently (agent deactivation vs scraper deactivation), standardize them before shipping. Divergent behavior on shared data (`jobs` table) causes subtle bugs.
- Prefer rejection over queuing for concurrency limits unless there's a clear user need for automatic retry. Queues add state machine complexity that's hard to test end-to-end.

## Pain Points
- `run_tests.sh --fast` only looks in `tests/integration/`, can't run unit tests. Had to use `PYTHONPATH=src python -m pytest tests/unit/...` directly.
- Builder subagents can't edit files in the main worktree (permission model). Useful for research but have to apply code manually.
