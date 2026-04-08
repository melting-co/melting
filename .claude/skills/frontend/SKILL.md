---
name: frontend
description: Use when writing frontend code — React components, pages, hooks, forms, or styling. Covers component architecture, state management, accessibility, and performance patterns. Code lives in frontend/.
---

# Frontend Code

STARTER_CHARACTER = 🖼️

When starting, announce: "🖼️ Using FRONTEND skill — Writing frontend code"

## Pre-check

1. Read `agent_docs/architecture.md` for frontend structure
2. **Read 2-3 existing components** in `frontend/src/` to match patterns
3. Melting frontend stack:
   - React + TypeScript
   - Vite (dev server on port 5174)
   - File-based organization in `frontend/src/`

## Component Architecture

### Composition Over Inheritance

Build UIs by composing small, focused components:

```tsx
// Composed — each piece is reusable
<Card>
  <CardHeader>
    <CardTitle>{title}</CardTitle>
  </CardHeader>
  <CardContent>{children}</CardContent>
</Card>

// Monolithic — props explosion (avoid)
<Card title={title} subtitle={subtitle} icon={icon} actions={actions} footer={footer} />
```

### Component Types

| Type | Purpose | Example |
|------|---------|---------|
| **Page** | Route-level, data fetching, layout | `pages/DashboardPage.tsx` |
| **Feature** | Business logic, state, composes UI | `components/OrderForm.tsx` |
| **UI** | Presentation only, props in/render out | `components/ui/Button.tsx` |
| **Layout** | Structural wrapper | `components/layouts/Sidebar.tsx` |

## State Management

### Local State First

Start with `useState`. Only reach for global state when multiple unrelated components need the same data:

```tsx
// Local state — simple, contained
const [isOpen, setIsOpen] = useState(false)

// Context — only when truly shared (auth state, theme)
```

### Custom Hooks for Reusable Logic

Extract repeated stateful logic into hooks in `frontend/src/hooks/`.

## Form Patterns

Match existing form patterns in the codebase. Check if the project uses a form library or plain controlled components.

## Performance

- **`useMemo`** for expensive computations
- **`useCallback`** for callbacks passed to memoized children
- **`React.memo`** for components that receive stable props
- Don't memoize everything — only when there's a real performance issue

### Lazy Loading

Split large features into lazy-loaded chunks:

```tsx
const AdminPanel = lazy(() => import("./admin-panel"))
```

## Accessibility

Every component should be keyboard-navigable and screen-reader friendly:

- **Semantic HTML**: Use `<button>`, `<nav>`, `<main>`, `<form>` — not `<div onClick>`
- **Labels**: Every input needs a `<label>` or `aria-label`
- **Focus management**: Modal opens → focus first input. Modal closes → focus trigger.

## Process

### Step 1: Understand the UI
- What does the user see?
- What interactions are there?
- What data does it need?
- Where does it fit in the existing page/component tree?

### Step 2: Match Existing Patterns
Read existing components. Match:
- File naming and location
- Styling approach
- Import patterns
- TypeScript interface conventions

### Step 3: Build
1. Start with the static structure (HTML/JSX)
2. Add interactivity (state, handlers)
3. Wire up data (props, API calls, context)
4. Style it (match project's styling approach)
5. Add accessibility (labels, keyboard, focus)

### Step 4: Test
- **Component tests** — render and assert output (React Testing Library)
- **Visual QA** — use `/qa-browser` for Playwright-based visual testing
- **Manual check** — view in browser at `http://localhost:5174`

## Checklist

Before marking complete:
- [ ] Component matches existing patterns in codebase
- [ ] Semantic HTML used (no `<div>` buttons)
- [ ] Accessible (labels, keyboard navigation)
- [ ] Responsive (works on mobile if applicable)
- [ ] Loading and error states handled
- [ ] Matches project styling approach
- [ ] TypeScript types defined (no `any`)
