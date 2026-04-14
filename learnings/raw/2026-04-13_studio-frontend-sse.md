# Learnings: Studio Frontend SSE — 2026-04-13

## What Worked
- Direct EventSource connection to backend port bypasses Vite proxy buffering — SSE events arrive in real-time
- Using refs (not state) for streaming text and run status avoids re-renders during rapid SSE events
- Tool registry with `getToolTier()` cleanly classifies 60+ MCP tools into card/inline/silent tiers
- Chat-first layout is much more intuitive than canvas+hidden-chat for an agent that primarily returns text

## Mistakes Caught
- Design doc specified `/api/chat` but backend mounts at `/api/chat/sessions` — caused silent 405 errors. Always verify actual route prefix in `main.py` before writing frontend constants.
- Vite dev proxy (`http-proxy`) buffers SSE responses — EventSource connects, onerror fires immediately, creating 20+ reconnection loops. All connections read from a single asyncio.Queue, consuming each other's events.
- `@tailwindcss/typography` (`prose` class) is not included in Tailwind v4 by default. Custom CSS rules are more reliable for markdown rendering.

## New Conventions
- For SSE endpoints in dev: use direct backend connection (`http://localhost:${apiPort}`) with `import.meta.env.DEV` guard. Production uses relative path.
- Agent run activity should be modeled as an accumulated list (tools seen so far) not an exclusive phase — phases change too fast for the UI to show.
- Use `innerHTML` + `requestAnimationFrame` for high-frequency DOM updates that need to bypass React's reconciliation.

## Pain Points
- No way to test SSE delivery without actually sending a message and watching the UI — need a mock/test mode
- HMR invalidation of context providers requires full page refresh but there's no clear indicator of this
- Builder subagents don't have full context on runtime behavior (proxy buffering, route prefixes) — these bugs only surface during smoke testing
