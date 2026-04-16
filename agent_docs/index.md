# Agent Documentation Index

Reference documentation for the Melting codebase. Read this file first to find the right doc.

## Documentation Map

| Doc | Content | When to Read |
|-----|---------|--------------|
| [architecture.md](architecture.md) | Layer diagram, file structure, domain concepts | Starting new work |
| [frontend.md](frontend.md) | React/TS component types, state, performance, accessibility | Writing frontend code |
| [moving_pieces.md](moving_pieces.md) | All services, components, integrations | Understanding full system |
| [database.md](database.md) | Tables, columns, relationships | Writing DAOs, migrations |
| [agent-chat.md](agent-chat.md) | Agent chat system — SSE, run lifecycle, credits, Anthropic SDK | Working on agent chat |
| [api.md](api.md) | Endpoint contracts, response handler, rate limiting | Creating/modifying routes |
| [backend-patterns.md](backend-patterns.md) | DAO, Manager, Route patterns | Writing backend code |
| [testing.md](testing.md) | Test runner, fixtures, examples | Writing or debugging tests |
| [code-quality.md](code-quality.md) | Anti-patterns, fail-fast rules, layer rules | **Read before writing any code** |
| [mcp-server.md](mcp-server.md) | MCP tool categories, adding tools, key files | Adding MCP tools |
| [extension.md](extension.md) | Chrome extension architecture, WebSocket, panel, LinkedIn | Working on Chrome extension |
| [extension-form-extraction.md](extension-form-extraction.md) | Form field extraction, filling logic | Working on form extraction/filling |
| [document-generation.md](document-generation.md) | Tailored resumes, cover letters, PDF rendering | Working on document generation |
| [scraper.md](scraper.md) | ATS connectors, browser automation, queue, webhooks | Working on scraper service |
| [context-state.md](context-state.md) | Spec folders, sessions, audit log, learnings, memory | Understanding state management |
| [agent-ux-engineering.md](agent-ux-engineering.md) | MCP tool design, skill design, context efficiency | Working on the AI layer (tools, skills, prompts) |

## Quick Links

- **Run tests**: `./tests/run_tests.sh`
- **Check logs**: `tail -100 logs/server.log`
- **Database schema**: `scripts/create_database.sql`
- **Start dev server**: `./scripts/run_dev_server.sh`

## Architecture Summary

```
Routes → Managers → DAOs → PostgreSQL
  ↓         ↓         ↓
 HTTP    Business   Data Access
 Thin    Logic      (BaseDAO)
```

**Never skip layers.** Routes call managers, managers call DAOs.
