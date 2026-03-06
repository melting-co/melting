# Conductor Workspace Scripts

Scripts for setting up and running Melting in [Conductor](https://conductor.build) workspaces.

## Quick Start

If you have Conductor configured (via `conductor.json`), scripts run automatically:
- **Setup script** runs when workspace is created
- **Run script** runs when you click the play button
- **Archive script** runs before workspace is archived

Manual commands:
```bash
# First time setup (run once per workspace)
./conductor/setup_workspace.sh

# Start dev server with MCP
./conductor/run_dev_mcp.sh
```

## conductor.json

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

**Fields:**
- `scripts.setup` - Runs when workspace is created
- `scripts.run` - Runs when you click the play button
- `scripts.archive` - Runs before workspace is archived
- `runScriptMode` - `"concurrent"` allows running test/dev/scraper servers simultaneously

**Note:** Personal Repository Settings override conductor.json. Clear your settings to use the shared config.

## Scripts

| Script | Purpose |
|--------|---------|
| `setup_workspace.sh` | One-time workspace setup |
| `run_dev_mcp.sh` | Run all services (backend, frontend, scraper) + Cloudflare tunnel + MCP |
| `run_scraper.sh` | Run scraper service standalone on port 8001 |
| `run_tests.sh` | Run tests (wrapper for `tests/run_tests.sh`) |
| `pre-commit-hook.sh` | Git hook that blocks `logs/` and `plans/` from being committed |
| `archive_workspace.sh` | Cleanup script for archiving (copy to Conductor settings) |

## What `run_dev_mcp.sh` Starts

When you click **Run** in Conductor, this script starts:

| Service | Port | Log File |
|---------|------|----------|
| Backend (FastAPI) | `$CONDUCTOR_PORT` (dynamic) | `logs/server.log` |
| Frontend (Vite) | 5174 | `logs/frontend.log` |
| Scraper | 8001 | `logs/scraper.log` |
| Cloudflare Tunnel | — | `/tmp/cloudflared_mcp_*.log` |

It also updates your Claude Desktop config with the tunnel URL for MCP access.

## What `setup_workspace.sh` Does

1. **Creates `plans/` directory** with template files for documenting your work:
   - `spec_doc.md` - Requirements and scope
   - `implementation_plan.md` - Tasks and approach
   - `progress_log.md` - Session-by-session progress

2. **Updates `.gitignore`** to make `logs/` and `plans/` visible in Conductor

3. **Installs pre-commit hook** that prevents `logs/` and `plans/` from being committed

4. **Sets up `.env` files** (symlink or copy):
   - If `$CONDUCTOR_ROOT_PATH/.env` exists → symlinks to it (shared secrets)
   - Otherwise → copies from `.env.example` with local dev defaults

5. **Sets up Python environments** (main app + scraper)

6. **Reinstalls frontend dependencies** (fixes node_modules corruption from workspace syncing)

7. **Finds dev user** and adds `MCP_USER_ID` to `.env`

## Plans Directory

The `plans/` directory is for documenting your work in each Conductor workspace:

```
plans/
├── spec_doc.md           # What you're building and why
├── implementation_plan.md # How you'll build it (tasks, files to modify)
└── progress_log.md       # What you did each session
```

These files are:
- **Visible in Conductor** (commented out of `.gitignore`)
- **Never committed** (blocked by pre-commit hook)
- **Local to each workspace**

## Pre-commit Hook

The hook (`pre-commit-hook.sh`) provides three checks:

### 1. Blocks `logs/` and `plans/` (hard reject)

```
COMMIT BLOCKED: Conductor workspace files detected

The following files should not be committed:
  - plans/spec_doc.md
  - logs/server.log

To unstage them: git reset HEAD logs/ plans/
```

### 2. Runs linters in quick mode (hard reject)

Runs `./scripts/run_all_linters.sh --quick` which includes:
- Ruff (Python linter)
- Mypy (type checking)
- Bandit (security scanner)
- Custom architecture checkers (DAO usage, SQL injection, etc.)

```
COMMIT BLOCKED: Linter checks failed

Fix the issues above and try again.
To auto-fix some issues: ./scripts/run_all_linters.sh --fix
```

### 3. Warns about undocumented files (soft warning)

If you're committing files not mentioned in `implementation_plan.md` or `progress_log.md`:

```
WARNING: Some files are not documented in your plan

The following staged files are not mentioned in:
  - plans/implementation_plan.md
  - plans/progress_log.md

  - src/melting/core/new_feature.py

Consider documenting these changes before committing.
(This is a warning only - commit will proceed)
```

## Archive Script

The `archive_workspace.sh` script cleans up external resources when you archive a workspace.

**What it cleans up:**

*External resources:*
- `/tmp/cloudflared_mcp_*.log` - Tunnel log files
- Lingering `cloudflared` processes for this workspace
- `melting` entry from Claude Desktop's MCP config

*Large directories (speeds up archive):*
- `frontend/node_modules/` - Regeneratable with `npm install`
- `venv/`, `services/scraper-v2/.venv/` - Python virtual environments
- `logs/`, `plans/` - Workspace-specific files

**Setup:** Already configured in `conductor.json`. If you have personal Repository Settings overriding it, either clear them or copy the script contents into the **Archive** field.

**Note:** The database and GCS bucket are intentionally shared across workspaces and are NOT cleaned up.

## Logs Directory

Log files are visible in Conductor for debugging:

- `logs/server.log` - Backend API logs (check this for backend errors)
- `logs/frontend.log` - Vite dev server logs
- `logs/scraper.log` - Scraper service logs
- `logs/test_server.log` - Test server logs (when running tests)

These are blocked from commits by the pre-commit hook.

## Workflow

1. **Start a new workspace** in Conductor
2. **Run setup**: `./conductor/setup_workspace.sh`
3. **Document your plan** in `plans/implementation_plan.md`
4. **Start dev server**: `./conductor/run_dev_mcp.sh`
5. **Log progress** in `plans/progress_log.md`
6. **Commit your code** (plans and logs are automatically blocked)
7. **Create PR** when ready

## Sharing Secrets Across Workspaces

To avoid re-entering API keys for every new workspace, create a `.env` at the Conductor repo root:

```bash
# One-time setup: create root .env with your secrets
cp .env.example "$CONDUCTOR_ROOT_PATH/.env"
# Edit with your actual API keys (OPENAI_API_KEY, etc.)

# Also for scraper:
mkdir -p "$CONDUCTOR_ROOT_PATH/services/scraper-v2"
cp services/scraper-v2/.env.example "$CONDUCTOR_ROOT_PATH/services/scraper-v2/.env"
```

The setup script will automatically symlink to these files when creating new workspaces.

**Root `.env` should contain:**
```
# Database (local dev)
DB_NAME=melting_v2_db
DB_HOST=localhost
DB_PORT=5432
DB_USER=your_user
DB_PASSWORD=your_password

# API Keys (your actual keys)
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...

# Local scraper settings
SCRAPER_SERVICE_URL=http://localhost:8001
SCRAPER_AUTH_TOKEN=dev-token
SCRAPER_WEBHOOK_SECRET=dev-webhook-secret
```
