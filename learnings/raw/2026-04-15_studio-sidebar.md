# Learnings: Studio Sidebar — 2026-04-15

## What Worked
- Full-bleed route pattern in AppLayout: `FULL_BLEED_ROUTES` set + conditional classes is a clean way to make specific pages fill the viewport without footer/scroll. Reusable for any future full-screen page.
- Using `<div role="button">` instead of `<button>` when you need interactive children (like a delete button inside a clickable row). Browsers don't allow nested buttons.
- Always `refetchSessions()` after delete as a belt-and-suspenders pattern. Don't rely solely on optimistic local state updates when the API response format (204 No Content) could cause issues.

## Mistakes Caught
- Nested `<button>` elements silently break click handlers — no error, just doesn't work. The fix is straightforward but the symptom is confusing.
- Native `title` tooltips are unreliable in practice. Always use CSS tooltips for hover explanations.

## New Conventions
- `FULL_BLEED_ROUTES` in `AppLayout.tsx` — add routes to this set when a page needs viewport-locked layout with no footer.

## Pain Points
- Brainstorm decisions (canvas model, company-scoped sections, UI command broker) took time to explore and then reject. The rejection was correct, but the exploration cost context. Could have reached "inline cards are fine for v1" faster.
