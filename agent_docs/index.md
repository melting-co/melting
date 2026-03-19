# Agent Documentation Index

Reference documentation for the Melting codebase. Read this file first to find the right doc.

## Documentation Map

| Doc | Content | When to Read |
|-----|---------|--------------|
| [architecture.md](architecture.md) | Layer diagram, file structure | Starting new work |
| [moving_pieces.md](moving_pieces.md) | All services, components, integrations | Understanding full system |
| [database.md](database.md) | Tables, columns, relationships | Writing DAOs, migrations |
| [api.md](api.md) | Endpoint contracts, response handler, rate limiting | Creating/modifying routes |
| [backend-patterns.md](backend-patterns.md) | DAO, Manager, Route patterns | Writing backend code |
| [testing.md](testing.md) | Test runner, fixtures, examples | Writing or debugging tests |
| [code-quality.md](code-quality.md) | Anti-patterns, fail-fast rules, layer rules | **Read before writing any code** |
| [mcp-extension.md](mcp-extension.md) | MCP server, Chrome extension, auto-apply | Working on AI integration |
| [document-generation.md](document-generation.md) | Tailored resumes, cover letters, PDF rendering | Working on document generation |
| [extension-form-extraction.md](extension-form-extraction.md) | Form field extraction, filling logic | Working on Chrome extension |
| [agent-ux-engineering.md](agent-ux-engineering.md) | Building agent-friendly UX | Designing for MCP/Claude |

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
