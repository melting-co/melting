# MCP Server Migration

**Date:** 2025-01-16
**Status:** In Progress

## Overview

Migrated MCP server from separate GCE VM (`mcp.melting.live:8080`) to a sub-application mounted at `/mcp` in the main FastAPI app (`melting.live/mcp`).

### Benefits
- Eliminates separate VM infrastructure (~$25-50/month savings)
- Shares database connection pool
- Single deployment, single log file
- JWT secret automatically shared

## Changes Made

### Backend
| File | Change |
|------|--------|
| `pyproject.toml` | Removed `melting-mcp` script entry |
| `src/melting/api/servers/main.py` | Mount MCP at `/mcp` using `http_app(path="/")` |
| `src/melting/core/auth/auth_middleware.py` | Added `/mcp/` to public endpoints |
| `src/melting/mcp_server/app.py` | Updated base URL to `{BASE_URL}/mcp`, added `get_mcp_http_app()` |

### Deleted Files (Standalone MCP Server)
- `src/melting/mcp_server/__main__.py`
- `src/melting/mcp_server/server.py`
- `src/melting/mcp_server/todos.md`
- `src/melting/mcp_server/deploy/` (Dockerfile, README, cloudbuild.yaml, deploy.sh, nginx.conf, setup-gce.sh)

### Frontend
| File | Change |
|------|--------|
| `frontend/src/lib/mcp-content.ts` | Updated URL: `mcp.melting.live/sse` → `melting.live/mcp` |
| `frontend/src/pages/docs/MCPSetupPage.tsx` | Removed token/CLI setup, updated for OAuth 2.1 |

## URL Changes

| Endpoint | Before | After |
|----------|--------|-------|
| MCP Server | `mcp.melting.live/sse` | `melting.live/mcp` |

OAuth endpoints unchanged (already at `melting.live`).

---

## Testing Checklist

### Pre-Deploy
- [ ] Run local dev server: `./scripts/run_dev_server.sh`
- [ ] Verify `/mcp` endpoint responds

### Post-Deploy (Production)
- [ ] Verify OAuth metadata returns correct resource URL:
  ```bash
  curl https://melting.live/.well-known/oauth-protected-resource
  # Should return: {"resource": "https://melting.live/mcp", ...}
  ```
- [ ] Verify MCP endpoint is accessible:
  ```bash
  curl -I https://melting.live/mcp
  ```
- [ ] Test Claude Desktop OAuth flow:
  1. Update config to use `https://melting.live/mcp`
  2. Restart Claude Desktop
  3. Trigger a tool (e.g., "Show my tracked companies")
  4. Should redirect to login → consent → tool executes
- [ ] Verify scope enforcement (mcp:read vs mcp:write)
- [ ] Verify main API routes still work

---

## GCP Cleanup Tasks

After verifying production works, remove these GCP resources:

### 1. Compute Engine VM
```bash
# Delete the MCP server VM
gcloud compute instances delete mcp-server --zone=us-central1-a

# Delete associated disk (if not auto-deleted)
gcloud compute disks delete mcp-server --zone=us-central1-a
```

### 2. DNS Record
```bash
# Find your DNS zone name
gcloud dns managed-zones list

# Delete the A record for mcp.melting.live
gcloud dns record-sets delete mcp.melting.live --type=A --zone=YOUR_ZONE_NAME
```

### 3. Firewall Rules
```bash
# List and delete MCP-specific rules
gcloud compute firewall-rules list --filter="name~mcp"
gcloud compute firewall-rules delete mcp-server-allow-http  # if exists
```

### 4. Static IP Address
```bash
# List and release MCP static IP
gcloud compute addresses list --filter="name~mcp"
gcloud compute addresses delete mcp-server-ip --region=us-central1  # if exists
```

### 5. SSL Certificate (if separate)
```bash
gcloud compute ssl-certificates list --filter="name~mcp"
```

### Quick Verification
```bash
# Find all MCP-related resources
gcloud compute instances list --filter="name~mcp"
gcloud compute addresses list --filter="name~mcp"
gcloud compute firewall-rules list --filter="name~mcp"
gcloud compute disks list --filter="name~mcp"
```

---

## CI/CD Tasks

- [ ] Re-enable lint in CI (was disabled during development)
- [ ] Re-enable tests in CI
- [ ] Verify CI pipeline passes with new changes

---

## Rollback Plan

If issues arise in production:

1. Revert the `main.py` mount changes
2. Restart the GCE VM: `gcloud compute instances start mcp-server --zone=us-central1-a`
3. No database or OAuth changes needed (URLs support both)

---

## Notes

- MCP server now shares the main app's database connection pool
- Authentication handled by FastMCP's `JWTVerifier` (same JWT secret)
- Scope enforcement via `ScopeMiddleware` in `mcp_server/auth.py`
