# MCP Server Audit — Middleware, Auth & Error Handling

**Date**: 2026-03-07
**FastMCP**: 2.14.5 (`>=2.12.0,<3.0`)
**Branch**: `davis-cohen-3/fastmcp-middleware-audit`

---

## Summary

Full stability audit of the MCP server for remote LLM connectors (Claude Desktop, mcp-remote). Verified middleware ordering, error handling, OAuth 2.1 token flow, and ASGI routing. Five issues found; four fixed, one accepted as low risk.

| Issue | Severity | Resolution |
|-------|----------|------------|
| A. Missing JWT issuer/audience validation | Medium | **Fixed** — added `issuer` + `audience` to JWTVerifier and token claims |
| B. Scope enforcement disabled | Medium | **Fixed** — added `ScopeEnforcementMiddleware` |
| C. Dead code (`get_user_id`, `get_scopes`, `_check_scope_for_tool`) | Low | **Fixed** — removed dead code, migrated 5 resource files |
| D. In-memory state resets on deploy | Low | **Accepted** — mitigated by token expiry and self-healing caches |
| E. `root_path` check skips empty string | Low | **Fixed** — `scope.get()` → `"root_path" in scope` |

---

## Architecture

```
LLM Client (Claude Desktop / mcp-remote)
    │
    ▼  OAuth 2.1 + PKCE (S256)
MCPRoutingMiddleware (ASGI, intercepts /mcp, strips prefix)
    │
    ▼
FastMCP HTTP App (Starlette + SSE)
    │  RemoteAuthProvider → JWTVerifier (HS256, issuer + audience validated)
    │
    ▼  FastMCP middleware chain (first-added = outermost)
RateLimit.on_request
  → Logging.on_call_tool
    → ErrorHandler.on_call_tool
      → ScopeEnforcement.on_call_tool
        → ToolWrapper (exception → ToolError)
          → Tool function
```

### Key Files

| File | Purpose |
|------|---------|
| `src/melting/mcp_server/app.py` | FastMCP instance, middleware, tool wrapper |
| `src/melting/mcp_server/auth.py` | `get_current_user_id()`, `require_admin_user_id()` |
| `src/melting/core/mcp_oauth_manager.py` | OAuth 2.1 flows, token issuance, PKCE, revocation |
| `src/melting/api/routes/mcp_oauth.py` | OAuth HTTP endpoints (well-known, authorize, token, register, revoke) |
| `src/melting/api/servers/main.py` | FastAPI app, `MCPRoutingMiddleware`, lifespan |

---

## Middleware

### Order (verified correct)

FastMCP's `_apply_middleware` uses `reversed(self.middleware)` — first-added = outermost.

```python
mcp.add_middleware(MeltingRateLimitingMiddleware(...))  # 1. outermost — reject early
mcp.add_middleware(MCPLoggingMiddleware())               # 2. capture full lifecycle
mcp.add_middleware(MeltingErrorHandlingMiddleware())      # 3. convert exceptions → ToolError
mcp.add_middleware(ScopeEnforcementMiddleware())          # 4. innermost — check read/write scope
```

### Hook dispatch per middleware

FastMCP builds: `on_message → on_request → on_call_tool → call_next`. Rate limiting overrides `on_request` (runs for all requests). Others override `on_call_tool` (runs only for tool calls). Rate limiting always executes first.

### Scope enforcement

Convention-based: tools starting with `get_`, `list_`, `search_`, `find_` require `mcp:read`. All other tools require `mcp:write`. `mcp:write` implies `mcp:read`.

---

## Error Handling

### Three defensive layers

| Layer | Location | Catches |
|-------|----------|---------|
| Tool wrapper | `_wrap_tool_function()` | Exceptions from tool body |
| Error middleware | `MeltingErrorHandlingMiddleware` | Exceptions from DI, param resolution |
| FastMCP internals | `ToolManager.call_tool` | Anything that escapes layers 1-2 |

### Exception mapping (layers 1 and 2)

| Exception | ToolError message | Logs |
|-----------|------------------|------|
| `ToolError` | Pass through | Debug |
| `AuthenticationException` | "Authentication required: {detail}" | Warning |
| `AuthorizationException` | "Access denied: {detail}" | Warning |
| `ValidationException` | `str(e)` (user-safe) | Warning |
| `ExternalServiceAuthException` | "{service} authentication expired..." | Warning |
| `SystemOperationException` | "System error in {name}. Please try again." | Warning |
| Any other `Exception` | "Unexpected error in {name}. Please try again." | Error + traceback |

### `RateLimitError`

Extends `McpError` (not `ToolError`). Handled by FastMCP at the JSON-RPC protocol level. Returns error code `-32000`.

### `mask_error_details=False`

Correct setting. Our tool wrapper already sanitizes all messages before they become `ToolError`, so FastMCP's masking is unnecessary. Lets `ValidationException` user-friendly messages pass through.

### Result

Every error path produces a well-formed MCP response. LLM connectors always receive either a `CallToolResult` with `isError=True` or a JSON-RPC error. No raw 500s, no malformed responses, no silent failures.

---

## Authentication

### OAuth 2.1 flow

1. Discovery: `/.well-known/oauth-protected-resource` → `/.well-known/oauth-authorization-server`
2. Dynamic client registration: `POST /api/mcp/register` (RFC 7591)
3. Authorization: `GET /api/mcp/authorize` with PKCE (S256 only)
4. Consent: User approves in browser → redirect with auth code
5. Token exchange: `POST /api/mcp/token` (PKCE validated)
6. Refresh: Token rotation with 30-second grace period
7. Revocation: `POST /api/mcp/revoke` (RFC 7009)

### Token structure (post-fix)

```json
{
  "sub": "user_id",
  "client_id": "mcp_cid_...",
  "scope": "mcp:read mcp:write",
  "jti": "unique_token_id",
  "iat": 1234567890,
  "exp": 1234571490,
  "token_type": "mcp_oauth",
  "iss": "https://melting.live",
  "aud": "melting"
}
```

### Token storage

| What | Storage | Security |
|------|---------|----------|
| Authorization codes | DB (SHA256 hash) | Single-use, 10-min expiry |
| Access tokens | JWT (not stored) | HS256 signed, 1-hour expiry, issuer + audience validated |
| Refresh tokens | DB (SHA256 hash) | 30-day expiry, rotation with 30s grace period |
| Revocations | DB + in-memory cache | Cache cleaned after token expiry window |

### Dev mode

Set `MCP_USER_ID` env var to bypass OAuth. User ID is read directly from the env var. No token validation.

---

## Accepted Risks

### In-memory state resets on deploy (Issue D)

Three caches in `McpOAuthManager` are in-memory only:

| Cache | Reset effect | Mitigation |
|-------|-------------|------------|
| `_consent_requests` | Mid-OAuth users get "Invalid or expired consent request" | 10-min TTL; flows complete in seconds; only affects first connection per client |
| `_cimd_cache` | Client metadata re-fetched from URL | Self-healing, no user impact |
| `_revoked_jtis` | Revoked tokens accepted until natural expiry | Max 1-hour window; DB stores revocations for refresh token blocking |

**Decision**: Accepted. The consent request window is narrow, and the revocation cache gap is bounded by 1-hour token expiry. Persisting to DB adds complexity for extremely rare edge cases.

---

## FastMCP 2.14.5 Internals

Reference for future maintenance:

- `_apply_middleware` builds chain with `reversed(self.middleware)` — first-added = outermost
- Hook dispatch per middleware: `on_message → on_request/on_notification → on_call_tool`
- `RemoteAuthProvider.get_middleware()` adds `AuthenticationMiddleware` + `AuthContextMiddleware` to Starlette
- Token rejection: `verify_token()` returns `None` → `RequireAuthMiddleware` sends HTTP 401 before MCP protocol
- `ToolError` is a `FastMCPError` → passes through `ToolManager.call_tool` catch-all
- `RateLimitError` is an `McpError` → handled at JSON-RPC level, not middleware
- `FunctionTool.run` calls `type_adapter.validate_python(arguments)` → Pydantic validation errors bubble up

---

## Changes Made

### `src/melting/mcp_server/app.py`
- Added `issuer=api_base_url` and `audience="melting"` to `JWTVerifier`
- Moved `api_base_url` computation before `JWTVerifier` creation
- Added `ScopeEnforcementMiddleware` (convention-based read/write enforcement)
- Registered as 4th middleware (innermost, closest to tool)

### `src/melting/core/mcp_oauth_manager.py`
- Added `_get_api_base_url()` method
- `_create_access_token_jwt()` now always includes `iss` (base URL) and `aud` ("melting") claims
- Removed conditional `aud` (was only set when `resource` was provided)

### `src/melting/mcp_server/auth.py`
- Removed `get_user_id(ctx)` (duplicate of `get_current_user_id()`)
- Removed `get_scopes(ctx)` (unused)
- Removed `_check_scope_for_tool()` and `READ_ONLY_PREFIXES` (unused, replaced by middleware)
- Cleaned up unused imports (`Context`, `List`)

### `src/melting/mcp_server/resources/*.py` (5 files)
- Migrated `get_user_id(ctx)` calls to `get_current_user_id()`
- Updated imports accordingly

### `src/melting/api/servers/main.py`
- Fixed `MCPRoutingMiddleware` root_path check: `scope.get("root_path")` → `"root_path" in scope`
