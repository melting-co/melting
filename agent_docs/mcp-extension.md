# MCP Server & Chrome Extension

## Overview

Melting provides MCP tools for Claude to interact with job search data and automate applications via Chrome extension.

## MCP Server

Located in `src/melting/mcp_server/`.

### Tool Categories

| Category | Tools | Description |
|----------|-------|-------------|
| Company | search_companies, get_company, create_company | Company lookup/enrichment |
| Job | get_tracked_jobs, get_job, update_job | Job pipeline management |
| Contact | get_tracked_contacts, get_contact, update_contact | Contact management |
| Outreach | get_templates, save_message_draft, send_email | Email outreach |
| Application | get_form_structure, fill_form_fields, submit_application | Auto-apply via extension |
| User | get_user_profile, update_user_profile | User preferences |

### Key Files

```
mcp_server/
├── app.py              # FastMCP application
├── auth.py             # MCP authentication
├── tools/
│   ├── application_tools.py  # Auto-apply tools
│   ├── job_tools.py
│   ├── company_tools.py
│   ├── contact_tools.py
│   ├── outreach_tools.py
│   └── user_tools.py
└── models/             # Response models
```

## Chrome Extension

Located in `extension/`.

### Architecture

```
Claude (MCP) → WebSocket → Background.js → Content.js → Form
```

### Key Files

| File | Purpose |
|------|---------|
| `manifest.json` | Extension manifest (Manifest V3) |
| `background.js` | Service worker, WebSocket connection |
| `content.js` | Form extraction and filling |
| `popup/` | Extension popup UI |

### Commands

The extension handles these commands via WebSocket:

| Command | Description |
|---------|-------------|
| `EXTRACT_FORM` | Extract form fields from current page |
| `FILL_FIELDS` | Fill form fields with provided values |
| `SUBMIT_FORM` | Submit the application form |
| `GET_STATUS` | Check extension connection status |

## Auto-Apply Flow

1. **Claude calls** `get_form_structure(job_id)`
2. **MCP server** sends WebSocket command to extension
3. **Extension** opens job URL, extracts form fields
4. **Returns** field structure to Claude
5. **Claude calls** `fill_form_fields(job_id, tab_id, fields)`
6. **Extension** fills form with user data
7. **Claude calls** `submit_application(job_id, tab_id)`
8. **Extension** submits form, confirms success

## WebSocket Handler

Located in `src/melting/infra/extension_websocket.py`.

Handles bidirectional communication between server and extension:

```python
# Server → Extension
await websocket.send_json({
    "command": "EXTRACT_FORM",
    "job_id": "uuid",
    "url": "https://..."
})

# Extension → Server
{
    "type": "FORM_EXTRACTED",
    "fields": [...],
    "tab_id": 123
}
```

## Development

### Test Extension Locally

1. Load unpacked extension in Chrome (`chrome://extensions`)
2. Point extension at `ws://localhost:8000/ws/extension`
3. Login via popup
4. Use MCP tools via Claude

### Debug

- Extension logs: Chrome DevTools → background.js console
- Server logs: `logs/server.log`
- WebSocket messages logged at DEBUG level

## Field Types

Form fields extracted by extension:

| Type | Description |
|------|-------------|
| `text`, `email`, `tel` | Text input fields |
| `select` | Dropdown with options |
| `radio` | Radio button group |
| `checkbox` | Boolean checkbox |
| `file` | File upload (resume) |
| `textarea` | Multi-line text |

## Draft Persistence

- Drafts saved to `application_drafts` table
- Auto-restored when user returns to form
- Cleared after successful submission
