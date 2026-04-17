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

## Studio (Agent Chat UI)

The Studio page (`pages/StudioPage.tsx`) is the agent chat interface. Three-panel layout: sidebar, chat, canvas.

### Key Components

| Component | Purpose |
|-----------|---------|
| `SessionSidebar` | Session list, new chat (model picker), delete |
| `ChatPanel` | Message list + chat bar, manages expanded/collapsed states |
| `ChatBar` / `ChatBarExpanded` / `ChatBarCollapsed` | Input area with send, auto-resize |
| `MessageList` | Renders user + assistant messages |
| `AssistantMessage` | Markdown rendering, inline tool chips, streaming text |
| `AgentActivity` | Shows tool calls in progress during streaming |
| `ModelToggle` | Sonnet/Haiku model selector (in sidebar on new chat) |
| `CanvasArea` | Structured result cards (companies, jobs, contacts) |

### Contexts

| Context | Purpose |
|---------|---------|
| `AgentSessionContext` | Session CRUD, message sending, run state, tabs |
| `AgentConnectionContext` | SSE connection lifecycle, reconnection |

### Hooks

| Hook | Purpose |
|------|---------|
| `useAgentSSE` | Subscribes to multiplexed SSE stream, routes events by run_id |
| `useChatSessions` | Session list CRUD |
| `useChatMessages` | Message fetching for a session |
| `useCredits` | User credit balance display |
| `useAdmin` | Admin page data (users, credits, agent spend) |

### SSE Client Pattern

The frontend maintains one SSE connection per user session via `AgentConnectionContext` (app-level). Events include `run_id` and `session_id` so they route to the correct chat tab. The connection auto-reconnects with exponential backoff on disconnect.

`AgentSessionContext` (StudioPage-level) subscribes via a stable ref-based callback — the subscriber is created once and never torn down on state changes. On mount and SSE reconnect, it calls `recoverActiveRuns()` to restore in-flight run state from the backend. See `agent_docs/agent-chat.md` for details.

## Accessibility

- **Semantic HTML**: Use `<button>`, `<nav>`, `<main>`, `<form>` — not `<div onClick>`
- **Labels**: Every input needs a `<label>` or `aria-label`
- **Focus management**: Modal opens → focus first input. Modal closes → focus trigger.
