# UI Testing

By using the Playwright MCP server with Claude Code, you can automate testing the UI.

## How It Works

Claude Code has access to browser automation tools via Playwright MCP:

- Navigate to pages
- Take accessibility snapshots
- Click buttons and links
- Fill forms
- Verify page state

## Usage

Ask Claude Code to test UI flows:

- "Test the login flow"
- "Verify the job tracking page loads correctly"
- "Check that the form validation works"

Claude Code will use the Playwright tools to interact with the browser and verify behavior.
