# Learnings: Credit Enforcement Simplification — 2026-04-15

## What Worked
- `asyncio.gather` for independent DB calls is a clean way to avoid adding round-trips when layering new checks onto existing flows
- Having `deduct()` return all columns needed for downstream logic (via RETURNING) eliminates follow-up queries
- Single-row config tables with `CHECK (id = 1)` are a clean pattern for platform-level settings

## Mistakes Caught
- Tried to create a new migration for a schema change that belongs in an unpushed existing migration — always check if the latest migration has been deployed before creating a new one

## New Conventions
- When adding pre-run validation checks, consider whether they can be parallelized with existing checks via `asyncio.gather`
- DAO write methods should return all fields the caller needs (not just the primary value) to avoid follow-up reads

## Pain Points
- Test database name confusion (`melting_v2_db` vs `melting_test_v2`) — need to check conftest.py for the canonical name
