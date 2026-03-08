# MCP Server

Model Context Protocol (MCP) server for Melting, enabling AI assistants like Claude Desktop to interact with your job search data.

## Architecture Overview

The MCP server is mounted as a sub-application within the main FastAPI app at `/mcp`. This eliminates the need for a separate deployment while sharing the database connection pool and JWT infrastructure.

```
┌─────────────────────────────────────────────────────────────┐
│                     Main FastAPI App                         │
│                    (melting.live)                            │
├─────────────────────────────────────────────────────────────┤
│  MCPRoutingMiddleware                                        │
│  ├── /mcp/* → MCP Server (FastMCP)                          │
│  └── /* → FastAPI Routes                                     │
├─────────────────────────────────────────────────────────────┤
│  OAuth 2.1 Endpoints (/api/mcp/*)                           │
│  ├── GET  /authorize     - Authorization (PKCE)             │
│  ├── POST /token         - Token exchange/refresh           │
│  ├── POST /register      - Dynamic client registration      │
│  └── POST /revoke        - Token revocation                 │
├─────────────────────────────────────────────────────────────┤
│  Well-Known Metadata (/.well-known/*)                       │
│  ├── /oauth-authorization-server  - RFC 8414                │
│  └── /oauth-protected-resource    - RFC 9728                │
└─────────────────────────────────────────────────────────────┘
```

## How It Works

### 1. Server Integration (`main.py`)

The MCP server is integrated via `MCPRoutingMiddleware` at the ASGI level:

```python
class MCPRoutingMiddleware:
    async def __call__(self, scope, receive, send):
        if scope["path"].startswith("/mcp"):
            # Route to MCP app, strip /mcp prefix
            scope["path"] = scope["path"][4:] or "/"
            await self.fastapi_app.state.mcp_app(scope, receive, send)
        else:
            await self.fastapi_app(scope, receive, send)
```

The MCP app's lifespan is initialized inside the main app's lifespan to ensure proper task group initialization:

```python
async with mcp_http_app.router.lifespan_context(mcp_http_app):
    yield  # Server runs here
```

### 2. Authentication Flow

MCP uses OAuth 2.1 with PKCE for authentication:

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│ Claude       │     │   Melting    │     │    User      │
│ Desktop      │     │   Server     │     │   Browser    │
└──────┬───────┘     └──────┬───────┘     └──────┬───────┘
       │                    │                    │
       │ 1. Tool call       │                    │
       ├───────────────────>│                    │
       │                    │                    │
       │ 2. 401 + metadata  │                    │
       │<───────────────────┤                    │
       │                    │                    │
       │ 3. Open browser    │                    │
       │    /authorize?...  │                    │
       ├────────────────────┼───────────────────>│
       │                    │                    │
       │                    │ 4. Login + Consent │
       │                    │<───────────────────┤
       │                    │                    │
       │                    │ 5. Redirect with   │
       │                    │    auth code       │
       │<───────────────────┼────────────────────┤
       │                    │                    │
       │ 6. Exchange code   │                    │
       │    for tokens      │                    │
       ├───────────────────>│                    │
       │                    │                    │
       │ 7. Access token    │                    │
       │<───────────────────┤                    │
       │                    │                    │
       │ 8. Retry tool call │                    │
       │    with token      │                    │
       ├───────────────────>│                    │
       │                    │                    │
       │ 9. Tool result     │                    │
       │<───────────────────┤                    │
```

### 3. Token Validation

Tools extract user identity using FastMCP's `get_access_token()`:

```python
from fastmcp.server.dependencies import get_access_token

def get_current_user_id() -> str:
    token = get_access_token()
    return token.claims.get("sub")  # user_id from JWT
```

## Database Tables

Four tables in PostgreSQL store OAuth state:

### `mcp_oauth_clients`
Registered OAuth clients (both CIMD and dynamically registered).

| Column | Type | Description |
|--------|------|-------------|
| `client_id` | VARCHAR(255) PK | URL for CIMD clients, generated for registered |
| `client_name` | VARCHAR(255) | Human-readable name |
| `redirect_uris` | JSONB | Allowed redirect URIs |
| `grant_types` | JSONB | Allowed grants (default: auth_code, refresh) |
| `created_at` | TIMESTAMPTZ | Registration timestamp |

### `mcp_oauth_authorization_codes`
Single-use authorization codes with PKCE.

| Column | Type | Description |
|--------|------|-------------|
| `code_hash` | VARCHAR(64) PK | SHA-256 hash of the code |
| `client_id` | VARCHAR(255) FK | References clients |
| `user_id` | UUID FK | References users |
| `redirect_uri` | TEXT | Must match on exchange |
| `code_challenge` | VARCHAR(128) | PKCE challenge |
| `code_challenge_method` | VARCHAR(10) | Always "S256" |
| `scope` | TEXT | Granted scopes |
| `expires_at` | TIMESTAMPTZ | 10 minute expiry |
| `used_at` | TIMESTAMPTZ | Null until exchanged |

### `mcp_oauth_consents`
User consent records (skip consent for repeat authorizations).

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID PK | Consent ID |
| `user_id` | UUID FK | References users |
| `client_id` | VARCHAR(255) FK | References clients |
| `scopes` | JSONB | Sorted array: `["mcp:read"]` |
| `granted_at` | TIMESTAMPTZ | When consent was given |
| `revoked_at` | TIMESTAMPTZ | Null if active |

### `mcp_oauth_tokens`
Token records for revocation tracking and refresh rotation.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID PK | Token record ID |
| `client_id` | VARCHAR(255) FK | References clients |
| `user_id` | UUID FK | References users |
| `access_token_jti` | VARCHAR(64) UNIQUE | JWT ID for revocation |
| `refresh_token_hash` | VARCHAR(64) UNIQUE | SHA-256 of refresh token |
| `previous_refresh_token_hash` | VARCHAR(64) | Grace period support |
| `scope` | TEXT | Token scopes |
| `access_token_expires_at` | TIMESTAMPTZ | 1 hour default |
| `refresh_token_expires_at` | TIMESTAMPTZ | 30 days default |
| `revoked_at` | TIMESTAMPTZ | Null if active |

## Available Tools

Tools are defined in `tools/` and registered with the FastMCP instance:

| File | Tools |
|------|-------|
| `company_tools.py` | `search_companies`, `get_company`, `create_company`, `update_company`, `get_tracked_companies`, `get_pursuit_status`, `get_company_report`, `get_company_report_prompt`, `save_company_report` |
| `job_tools.py` | `get_tracked_jobs`, `get_job`, `update_job`, `get_company_jobs`, `discover_jobs`, `fetch_job_posting`, `update_job_details`, `save_extracted_jobs` |
| `contact_tools.py` | `get_tracked_contacts`, `get_contact`, `update_contact`, `enrich_contact`, `get_company_contacts`, `discover_contacts` |
| `outreach_tools.py` | `get_templates`, `save_message_draft`, `send_email`, `get_outreach_inbox`, `get_contact_conversation` |
| `sequence_tools.py` | `get_sequence`, `create_sequence`, `get_enrolled_contacts`, `update_enrollment` |
| `signal_tools.py` | `get_company_signals`, `get_hot_companies` |
| `user_tools.py` | `get_user_profile`, `get_resume_text`, `update_user_profile` |
| `application_tools.py` | `get_extension_status`, `get_form_structure`, `fill_form_fields`, `get_cover_letter_context`, `save_cover_letter`, `submit_application` |

### Consolidated Tools Pattern

Several tools use an `action` parameter for related operations:

- **`update_company(company_id, action, ...)`** - Actions: `track`, `update`, `untrack`
- **`update_contact(contact_id, action, ...)`** - Actions: `track`, `update`, `untrack`
- **`update_job(job_id, action, ...)`** - Actions: `track`, `update`, `untrack`
- **`update_enrollment(contact_id, action, ...)`** - Actions: `enroll`, `unenroll`, `pause`, `resume`
- **`get_sequence(sequence_id?, company_id?)`** - Get sequence by either ID or company

### User Profile Tools

The user profile tools are split for context efficiency:

| Tool | Tokens | Use Case |
|------|--------|----------|
| `get_user_profile` | ~500 | **Use frequently!** Job matching, outreach personalization, company fit evaluation. Returns structured profile (name, skills, preferences, pitch, etc.) WITHOUT resume text. |
| `get_resume_text` | 2-5K | **Use during onboarding only.** Returns raw resume text for extracting work history, skills, and building the initial profile. |
| `update_user_profile` | — | Update any profile fields. Supports partial updates. |

**Why split?** The resume text is 2-5K tokens but rarely needed after initial profile setup. By separating it, the AI can fetch the lightweight profile (~500 tokens) frequently without wasting context on resume text.

## Scopes

| Scope | Description |
|-------|-------------|
| `mcp:read` | Read-only access (search, list, get operations) |
| `mcp:write` | Full access (includes create, update, delete) |

## Configuration

### Environment Variables

| Variable | Description |
|----------|-------------|
| `BASE_URL` | Required in production. Base URL for OAuth endpoints (e.g., `https://melting.live`) |
| `JWT_SECRET_KEY` | Shared with main app for token signing/verification |
| `MCP_USER_ID` | Development only: bypass OAuth, use this user ID |

### Claude Desktop Configuration

```json
{
  "mcpServers": {
    "melting": {
      "command": "npx",
      "args": ["mcp-remote", "https://melting.live/mcp"]
    }
  }
}
```

Location: `~/Library/Application Support/Claude/claude_desktop_config.json`

## File Structure

```
mcp_server/
├── README.md           # This file
├── __init__.py
├── app.py              # FastMCP instance with RemoteAuthProvider
├── auth.py             # get_current_user_id(), require_admin_user_id() helpers
├── models/
│   └── application_responses.py  # Response models for application tools
└── tools/
    ├── __init__.py
    ├── application_tools.py  # Auto-apply & cover letter tools
    ├── company_tools.py
    ├── contact_tools.py
    ├── job_tools.py
    ├── outreach_tools.py
    ├── sequence_tools.py
    └── user_tools.py
```

## Related Files

| File | Purpose |
|------|---------|
| `api/servers/main.py` | MCPRoutingMiddleware, lifespan integration |
| `api/routes/mcp_oauth.py` | OAuth 2.1 endpoints |
| `core/mcp_oauth_manager.py` | OAuth business logic |
| `core/dao/mcp_oauth_dao.py` | Database operations |
| `tasks/mcp_oauth_cleanup.py` | Scheduled cleanup of expired tokens/codes |

## Development

### Local Testing with MCP_USER_ID

Set `MCP_USER_ID` environment variable to bypass OAuth during development:

```bash
export MCP_USER_ID="your-user-uuid-here"
./scripts/run_dev_server.sh
```

Then connect with MCP Inspector or similar tools without authentication.

### Adding New Tools

1. Create a new file in `tools/` or add to an existing one
2. Import the `mcp` instance from `app.py`
3. Decorate your async function with `@mcp.tool`
4. Use `Depends(get_current_user_id)` to inject the authenticated user

```python
from fastmcp.dependencies import Depends

from melting.mcp_server.app import mcp
from melting.mcp_server.auth import get_current_user_id

@mcp.tool
async def my_new_tool(
    param: str,
    user_id: str = Depends(get_current_user_id),
) -> dict:
    """Tool description shown to AI."""
    # user_id is injected via Depends and hidden from LLM tool schema
    # ... implementation
    return {"result": "..."}
```

5. Import the tool module in `app.py`'s `get_mcp_http_app()` function
