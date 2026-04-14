# Learnings: web-agent-chat (Studio Frontend Design) — 2026-04-13

## What Worked

- **Brainstorm before build:** The brainstorm skill surfaced critical UX decisions (two-surface model, ephemeral canvas, tab lifecycle) that would have been expensive to change mid-implementation.
- **Three parallel reviewers caught real issues:** The context split, navigation state loss, reconnect race, and API field mismatches were all caught before a single line of frontend code was written. Cost: ~3 minutes of parallel agent time. Value: days of debugging saved.
- **Investigating SSE payload before designing cards:** Discovered tool results were truncated to 200 chars — would have been a blocking discovery during implementation. Small backend fix resolved it preemptively.
- **Separating requirements/design/tasks for frontend:** Having a dedicated `requirements-studio-frontend.md` separate from the backend spec keeps scope clear and avoids conflating backend (done) with frontend (to do).

## Mistakes Caught

- **Single React Context for everything:** Would have caused severe performance issues (10-30 re-renders/sec from SSE token deltas). Caught by quality reviewer before implementation.
- **SSE tool_result missing data:** Custom tool results only had a 200-char summary. Builtin tool results had no tool name. Both needed for card rendering. Caught by spec reviewer cross-checking backend code against design types.
- **model vs model_override field name:** Design used `model` but backend expects `model_override`. Would have been silently ignored at runtime. Caught by spec reviewer.
- **PATCH vs PUT ambiguity:** Design constants didn't specify HTTP method. Implementer would likely default to PUT, getting a 405.

## New Conventions

- **Two-level context split for real-time features:** Connection/infra context at app level, domain/session context at feature level. Streaming data in useRef, not state.
- **EntityListCard<T> pattern:** Generic expandable card with renderItem prop. Reusable for any "list of entities with actions" display.
- **Tool visibility registry:** Static map from tool name → tier (card/inline/silent). Single source of truth for how tools appear in the UI.

## Pain Points

- **Specs are gitignored:** All brainstorm chunks, requirements, design, and task docs are local-only. If the machine dies, the spec work is lost. Not a problem today but worth noting.
