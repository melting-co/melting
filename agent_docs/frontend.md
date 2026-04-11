# Frontend

React + TypeScript, Vite dev server (default port 5174, auto-detected). Code lives in `frontend/src/`.

## Component Types

| Type | Purpose | Example |
|------|---------|---------|
| **Page** | Route-level, data fetching, layout | `pages/DashboardPage.tsx` |
| **Feature** | Business logic, state, composes UI | `components/OrderForm.tsx` |
| **UI** | Presentation only, props in/render out | `components/ui/Button.tsx` |
| **Layout** | Structural wrapper | `components/layouts/Sidebar.tsx` |

## Component Architecture

Composition over inheritance. Build UIs by composing small, focused components:

```tsx
// Composed — each piece is reusable
<Card>
  <CardHeader><CardTitle>{title}</CardTitle></CardHeader>
  <CardContent>{children}</CardContent>
</Card>

// Monolithic — props explosion (avoid)
<Card title={title} subtitle={subtitle} icon={icon} actions={actions} />
```

## State Management

Start with `useState`. Only reach for global state (Context) when multiple unrelated components need the same data. Extract repeated stateful logic into hooks in `frontend/src/hooks/`.

## Performance

- **`useMemo`** for expensive computations
- **`useCallback`** for callbacks passed to memoized children
- **`React.memo`** for components that receive stable props
- **`lazy()`** for code-splitting large features
- Don't memoize everything — only when there's a real performance issue

## Accessibility

- **Semantic HTML**: Use `<button>`, `<nav>`, `<main>`, `<form>` — not `<div onClick>`
- **Labels**: Every input needs a `<label>` or `aria-label`
- **Focus management**: Modal opens → focus first input. Modal closes → focus trigger.
