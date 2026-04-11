---
name: frontend
description: Use when writing frontend code — React components, pages, hooks, forms, or styling. Code lives in frontend/.
---

# Frontend Code

STARTER_CHARACTER = 🖼️

When starting, announce: "🖼️ Using FRONTEND skill — Writing frontend code"

## Pre-check

1. Read `agent_docs/frontend.md` for component types, state management, performance, and accessibility conventions
2. **Read 2-3 existing components** near where your code will live to match patterns

## Process

### Step 1: Understand the UI
- What does the user see?
- What interactions are there?
- What data does it need?
- Where does it fit in the existing page/component tree?

### Step 2: Match Existing Patterns
Read existing components. Match file naming, styling approach, import patterns, TypeScript interface conventions.

### Step 3: Build
1. Start with the static structure (HTML/JSX)
2. Add interactivity (state, handlers)
3. Wire up data (props, API calls, context)
4. Style it (match project's styling approach)
5. Add accessibility (labels, keyboard, focus)

### Step 4: Test
- **Component tests** — render and assert output (React Testing Library)
- **Visual QA** — use `/qa-browser` for Playwright-based visual testing
- **Manual check** — view in browser (default `http://localhost:5174`, check dev server output for actual port)

## Checklist

Before marking complete:
- [ ] Component matches existing patterns in codebase
- [ ] Semantic HTML used (no `<div>` buttons)
- [ ] Accessible (labels, keyboard navigation)
- [ ] Responsive (works on mobile if applicable)
- [ ] Loading and error states handled
- [ ] TypeScript types defined (no `any`)
