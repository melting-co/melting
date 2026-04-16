# Learnings: extension-response-schema — 2026-04-14

## What Worked

- Tracing a `KeyError` back through Python tool → manager → extension → JS source to find the exact return path that omitted the field. Reading all layers (Python, background JS, content JS) in sequence gave the full picture quickly.
- Asking "why hasn't this crashed in prod?" as a diagnostic question — the answer (agent silently retries) revealed that the crash was masked, not absent.

## Mistakes Caught

- Assumed `KeyError: 'navigated'` was in the manager's failure path. It was actually in the tool layer — the manager's failure path DOES include `final_url` for most extractor.js paths. The crash only happens via the specific terminal path in extractor.js that omits `navigated`.
- Started to apply a fix before confirming Bug 2 was already patched — caught before the edit went through.

## New Conventions

- When investigating an extension crash, check all three failure exit points: `content/index.js` catch, `extractor.js` return paths, `form-ops.js` catch. Each was written independently and has different field coverage.
- Response schema bugs in the extension are masked by agent retry behavior. A tool that returns an error causes the agent to retry, which may succeed — making the crash invisible to the user but visible in server logs.

## Pain Points

- The extension has no schema enforcement. Three independent `found: false` exit points, each with different fields. No TypeScript, no Zod, no shared response builder. Any new code path that adds a return can silently omit fields.
- The Python backend mixes hard key access (`result["navigated"]`) with `.get()` (`result.get("tab_id")`) on the same response object with no pattern — makes it hard to tell which fields are guaranteed.
