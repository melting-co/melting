# MCP Local Testing Guide

This guide explains how to test the Melting MCP server locally with Claude Desktop.

## Architecture

The MCP server runs as part of the main FastAPI application at `/mcp`. It uses Streamable HTTP transport.

## Quick Start

### 1. Start an HTTPS Tunnel

Claude Desktop requires HTTPS URLs. Use ngrok or cloudflared to create a tunnel to your local server:

**Option A: ngrok**
```bash
ngrok http 8000
```

Note the HTTPS URL (e.g., `https://abc123.ngrok-free.app`). This URL changes each time you restart ngrok.

**Option B: Cloudflare Tunnel (recommended)**
```bash
cloudflared tunnel --url http://localhost:8000
```

Note the HTTPS URL (e.g., `https://random-words.trycloudflare.com`). This URL changes each time you restart cloudflared.

### 2. Start the Dev Server with MCP Dev Mode

You need a valid user ID from your database. Find one with:

```bash
psql -d melting_v2_db -c "SELECT id, email FROM users LIMIT 5;"
```

Then start the server:

```bash
MCP_USER_ID=<your-user-id> ./scripts/run_dev_server.sh --mcp-dev
```

Example:
```bash
MCP_USER_ID=6b5a033c-5043-40a1-b1b4-f5ab8202e4b6 ./scripts/run_dev_server.sh --mcp-dev
```
### 3. Test the Connection

Verify MCP is working through ngrok:

```bash
./scripts/test_mcp_connection.sh https://<your-ngrok-url>
```

Or test locally:
```bash
./scripts/test_mcp_connection.sh
```

### 4. Configure Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "melting": {
      "command": "npx",
      "args": ["mcp-remote", "https://<your-ngrok-url>/mcp"]
    }
  }
}
```

Example:
```json
{
  "mcpServers": {
    "melting": {
      "command": "npx",
      "args": ["mcp-remote", "https://abc123.ngrok-free.app/mcp"]
    }
  }
}
```

> **Important:** Claude Desktop requires the `command`/`args` format with `mcp-remote`. Direct HTTP URLs (`"type": "http"`) are not supported.

### 5. Restart Claude Desktop

**Important:** Use **Cmd+Q** to fully quit Claude Desktop, then reopen. Just closing the window won't reload the MCP configuration.

### 6. Verify in Claude Desktop

You should see the Melting MCP tools available. Try asking:
> "What's my user profile?"

Or to build your profile from your resume:
> "Help me build my Melting profile"

## Full Local Testing Workflow

```bash
# Terminal 1: Start ngrok
ngrok http 8000

# Terminal 2: Start dev server with your user ID
MCP_USER_ID=6b5a033c-5043-40a1-b1b4-f5ab8202e4b6 ./scripts/run_dev_server.sh --mcp-dev

# Terminal 3: Test connection (optional)
./scripts/test_mcp_connection.sh

# Then update Claude Desktop config with ngrok URL and restart Claude Desktop
```

## Configuration Options

### Dev Mode (No Auth)

The `--mcp-dev` flag sets `MCP_USER_ID` which bypasses OAuth authentication:

```bash
# Use specific user ID from your database
MCP_USER_ID=abc123 ./scripts/run_dev_server.sh --mcp-dev
```

**Note:** `MCP_USER_ID` must be a valid user ID from your database. The default `dev-user` won't work unless you have a user with that ID.

### Production Mode (OAuth)

Without `--mcp-dev`, the MCP server requires OAuth 2.1 authentication:

```bash
./scripts/run_dev_server.sh
```

For production, use:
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

## Available MCP Tools

The Melting MCP server provides tools for job search automation:

| Category | Tools |
|----------|-------|
| **User** | `get_user_profile`, `get_resume_text`, `update_user_profile` |
| **Jobs** | `get_tracked_jobs`, `get_job`, `update_job`, `get_company_jobs`, `discover_jobs`, `fetch_job_posting`, `update_job_details`, `save_extracted_jobs` |
| **Companies** | `search_companies`, `get_company`, `create_company`, `update_company`, `get_tracked_companies`, `get_pursuit_status`, `get_company_report`, `save_company_report` |
| **Contacts** | `get_tracked_contacts`, `get_contact`, `update_contact`, `enrich_contact`, `get_company_contacts`, `discover_contacts` |
| **Outreach** | `get_templates`, `save_message_draft`, `send_email`, `get_outreach_inbox`, `get_contact_conversation` |
| **Sequences** | `get_sequence`, `create_sequence`, `get_enrolled_contacts`, `update_enrollment` |
| **Signals** | `get_company_signals`, `get_hot_companies` |

### User Profile Tools

| Tool | Description |
|------|-------------|
| `get_user_profile` | Returns structured profile (~500 tokens). Used frequently for job matching, outreach, etc. Does NOT include resume text. |
| `get_resume_text` | Returns raw resume text (2-5K tokens). Used during profile building/onboarding to extract skills and work history. |
| `update_user_profile` | Update profile fields (background, skills, preferences, pitch, etc.). Supports partial updates. |

## Debugging

### Log Locations

| Log | Location |
|-----|----------|
| **Server logs** | `logs/server.log` |
| **Claude Desktop logs** | `~/Library/Logs/Claude/main.log` |
| **MCP server logs** | `~/Library/Logs/Claude/mcp-server-melting.log` |

### Check Server Logs

```bash
tail -f logs/server.log
```

### Check Claude Desktop Logs

```bash
# Main Claude log
tail -f ~/Library/Logs/Claude/main.log

# MCP-specific logs
tail -f ~/Library/Logs/Claude/mcp-server-melting.log
```

### Get Current ngrok URL

```bash
curl -s http://127.0.0.1:4040/api/tunnels | jq -r '.tunnels[] | select(.proto=="https") | .public_url'
```

Or open http://127.0.0.1:4040 in your browser.

### Common Issues

#### "Could not load app settings" / Invalid config

**Cause:** Using wrong config format (e.g., `"type": "http"`).

**Fix:** Use the command/args format:
```json
{
  "mcpServers": {
    "melting": {
      "command": "npx",
      "args": ["mcp-remote", "https://<ngrok-url>/mcp"]
    }
  }
}
```

#### "URL must start with https"

**Cause:** Claude Desktop requires HTTPS URLs.

**Fix:** Use ngrok to create an HTTPS tunnel:
```bash
ngrok http 8000
```

#### "Failed to get user context"

**Cause:** `MCP_USER_ID` is not set or is not a valid user in the database.

**Fix:**
1. Start server with `--mcp-dev` flag
2. Use a valid user ID from your database:
```bash
psql -d melting_v2_db -c "SELECT id, email FROM users LIMIT 5;"
MCP_USER_ID=<valid-id> ./scripts/run_dev_server.sh --mcp-dev
```

#### Claude Desktop Not Showing Tools

**Causes:**
1. Claude Desktop not fully restarted (Cmd+Q required)
2. Invalid JSON in config file
3. ngrok URL changed (restart ngrok = new URL)

**Fix:**
1. Validate JSON: `cat ~/Library/Application\ Support/Claude/claude_desktop_config.json | jq .`
2. Check ngrok is running and URL matches config
3. Fully quit (Cmd+Q) and restart Claude Desktop

#### Connection Errors

**Cause:** Server or ngrok not running, or URL mismatch.

**Fix:**
1. Verify ngrok is running: `curl -s http://127.0.0.1:4040/api/tunnels`
2. Verify server is running: `curl http://localhost:8000/health`
3. Test MCP through ngrok: `./scripts/test_mcp_connection.sh https://<ngrok-url>`

## Testing MCP Endpoints Directly

The MCP server uses Streamable HTTP transport with SSE responses.

### Initialize Session

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "method": "initialize",
    "params": {
      "protocolVersion": "2024-11-05",
      "capabilities": {},
      "clientInfo": {"name": "test", "version": "1.0"}
    },
    "id": 1
  }'
```

Note the `mcp-session-id` header in the response - use it in subsequent requests.

### List Tools

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "Mcp-Session-Id: YOUR_SESSION_ID" \
  -d '{"jsonrpc": "2.0", "method": "tools/list", "id": 2}'
```

### Call a Tool

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "Mcp-Session-Id: YOUR_SESSION_ID" \
  -d '{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
      "name": "get_user_profile",
      "arguments": {}
    },
    "id": 3
  }'
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `MCP_USER_ID` | User ID for dev mode (bypasses OAuth) | None (must be set) |
| `BASE_URL` | OAuth authorization server URL | `http://localhost:8000` |
| `LOG_LEVEL` | Logging level | `INFO` |
