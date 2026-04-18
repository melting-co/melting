# Learnings: dnd-kit click conflict — 2026-04-18

## What Worked
- Confirming backend endpoint behavior via curl before debugging frontend — saved time by ruling out backend as the cause
- Checking `transformJob` in `usePipeline.ts` to understand why `next_interview` was always `undefined` — reading the data transformation layer is essential before writing conditional UI logic

## Mistakes Caught
- Conditioned the Cancel Interview button on `job.next_interview` — but `transformJob` hardcodes `next_interview: undefined` for all jobs, so the condition could never be true. Always trace data from API response through the transformation layer to the component before writing conditions on it.

## New Conventions
- When a button inside a dnd-kit `DndContext` doesn't fire `onClick`, the first thing to check is `PointerSensor` activation constraints. Adding `activationConstraint: { distance: 8 }` to `PointerSensor` is the standard fix — it prevents the sensor from claiming the pointer event until the user drags 8px, letting short taps pass through as clicks.

## Pain Points
- No DELETE request appeared in backend logs despite the button being visible and clickable-looking — made it hard to distinguish between "request not sent" vs "request sent but UI not updating". In future, add a temporary `console.log` or watch the network tab in DevTools before spending time tracing the code path.
