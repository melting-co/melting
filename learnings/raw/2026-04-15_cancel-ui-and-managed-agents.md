# Learnings: cancel-ui-and-managed-agents — 2026-04-15

## What Worked
- Detecting cancelled messages by ID prefix (`cancelled-`) is a clean zero-cost way to flag client-side-only state without changing the ChatMessage type
- Always creating the cancelled message (even with no streamed content) ensures the user always gets visual feedback

## Mistakes Caught
- BetaManagedAgentsTextBlock repr strings leak into message content when Anthropic Managed Agents runs are interrupted. The `str(event.content)` call in `agent_stream.py:89` converts the API response objects to their Python repr, which gets stored in the DB. Frontend regex strip is the pragmatic fix; a cleaner fix would be to extract just the text from content blocks on the backend.

## New Conventions
- When Anthropic API objects leak repr strings into user-facing content, strip them in the frontend rendering layer rather than trying to fix the serialization chain (multiple paths could produce them)

## Pain Points
- Managed Agents API interrupt behavior is opaque — the `BetaManagedAgentsTextBlock` type isn't documented well, and its repr leaking into stored messages was surprising
