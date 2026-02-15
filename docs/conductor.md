# Conductor Development

Guide for using [Conductor](https://conductor.build) for Melting development.

## Overview

Conductor provides cloud-based development workspaces with:
- Pre-configured environments
- Automatic setup and teardown
- Shared secrets across workspaces
- Claude Desktop integration via Cloudflare tunnels

## Configuration

The `conductor.json` file in the repo root configures Conductor for all team members:

```json
{
  "scripts": {
    "setup": "./conductor/setup_workspace.sh",
    "run": "./conductor/run_dev_mcp.sh",
    "archive": "./conductor/archive_workspace.sh"
  },
  "runScriptMode": "concurrent"
}
```

## Scripts

| Script | Purpose |
|--------|---------|
| `setup_workspace.sh` | One-time workspace setup (runs on create) |
| `run_dev_mcp.sh` | Run all services + Cloudflare tunnel + MCP |
| `archive_workspace.sh` | Cleanup before archiving |
| `pre-commit-hook.sh` | Blocks `logs/` and `plans/` from commits |

## Workflow

### 1. Create Workspace

When you create a new workspace, `setup_workspace.sh` runs automatically:

- Creates `plans/` directory with templates
- Sets up Python virtual environments
- Installs frontend dependencies
- Symlinks `.env` from shared secrets (if available)
- Finds dev user and sets `MCP_USER_ID`

### 2. Start Development

Click **Run** in Conductor or run:

```bash
./conductor/run_dev_mcp.sh
```

This starts:

| Service | Port | Log File |
|---------|------|----------|
| Backend (FastAPI) | `$CONDUCTOR_PORT` | `logs/server.log` |
| Frontend (Vite) | 5174 | `logs/frontend.log` |
| Scraper | 8001 | `logs/scraper.log` |
| Cloudflare Tunnel | — | `/tmp/cloudflared_mcp_*.log` |

The script also updates your Claude Desktop config with the tunnel URL.

### 3. Document Your Work

Use the `plans/` directory:

```
plans/
├── spec_doc.md           # What you're building and why
├── implementation_plan.md # How you'll build it
└── progress_log.md       # What you did each session
```

These files are:
- Visible in Conductor
- Never committed (blocked by pre-commit hook)
- Local to each workspace

### 4. Commit Changes

The pre-commit hook enforces:

1. **Blocks `logs/` and `plans/`** - These are workspace-specific
2. **Runs linters** - Must pass ruff, mypy, bandit, and custom checkers
3. **Warns about undocumented files** - Files not in your implementation plan

### 5. Archive Workspace

When archiving, `archive_workspace.sh` cleans up:

- Cloudflare tunnel processes
- MCP config entry in Claude Desktop
- Large directories (node_modules, venvs, logs)

## Sharing Secrets

To avoid re-entering API keys for every new workspace:

```bash
# One-time: create root .env with your secrets
cp .env.example "$CONDUCTOR_ROOT_PATH/.env"
# Edit with your actual API keys

# Also for scraper:
cp services/scraper/.env.example "$CONDUCTOR_ROOT_PATH/services/scraper/.env"
```

The setup script symlinks to these files in new workspaces.

## Logs

Log files are visible in Conductor for debugging:

| Log | Content |
|-----|---------|
| `logs/server.log` | Backend API logs |
| `logs/frontend.log` | Vite dev server logs |
| `logs/scraper.log` | Scraper service logs |
| `logs/test_server.log` | Test server logs |

## Manual Commands

```bash
# First time setup (if auto-setup didn't run)
./conductor/setup_workspace.sh

# Start dev server with MCP
./conductor/run_dev_mcp.sh

# Run tests
./tests/run_tests.sh

# Run scraper service standalone
./conductor/run_scraper.sh
```

## Troubleshooting

### Setup Script Didn't Run

If workspace setup didn't complete:

```bash
./conductor/setup_workspace.sh
```

### Missing Environment Variables

Check if `.env` exists and has required values:

```bash
cat .env | grep -E "^(DB_|OPENAI|JWT)"
```

If missing, copy from example:

```bash
cp .env.example .env
# Edit with your values
```

### Cloudflare Tunnel Not Working

Check tunnel logs:

```bash
tail -100 /tmp/cloudflared_mcp_*.log
```

Common issues:
- Port conflict: Another process using the backend port
- Authentication: Cloudflare credentials expired

### Pre-commit Hook Failing

If linters are failing:

```bash
# See what's wrong
./scripts/run_all_linters.sh

# Auto-fix what's possible
./scripts/run_all_linters.sh --fix
```

If blocking logs/plans accidentally staged:

```bash
git reset HEAD logs/ plans/
```
