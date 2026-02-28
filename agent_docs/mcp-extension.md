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
| Application | get_extension_status, get_form_structure, fill_form_fields, submit_application | Auto-apply via extension |
| Cover Letter | get_cover_letter_context, save_cover_letter | Cover letter generation |
| Resume | get_resume_context, save_tailored_resume, get_tailored_resume_preview | Tailored resume generation |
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

### WebSocket Message Types

All messages include a `correlation_id` (UUID) for async request/response matching. The backend sends a command, stores a `PendingRequest` future keyed by `correlation_id`, and awaits the response. The extension routes responses back via the same `correlation_id`.

**Backend → Extension:**

| Message Type | Description |
|---------|-------------|
| `extract_form` | Open URL in tab, extract form fields |
| `fill_form` | Fill form fields with provided values |
| `submit_form` | Submit the application form |

**Extension → Backend:**

| Message Type | Description |
|---------|-------------|
| `form_structure` | Response to `extract_form` with field data |
| `fill_result` | Response to `fill_form` with per-field results |
| `submit_result` | Response to `submit_form` with outcome |
| `form_submitted` | User clicked "Mark as Applied" (popup/panel) |
| `check_draft` | Content script checking for saved draft at current URL |

## Auto-Apply Flow

1. **Claude calls** `get_form_structure(job_id)`
2. **MCP server** sends WebSocket command to extension
3. **Extension** opens job URL, extracts form fields
4. **Returns** field structure to Claude
5. **Claude calls** `fill_form_fields(job_id, tab_id, fields)`
6. **Extension** fills form with user data
7. **Claude calls** `submit_application(job_id, tab_id)`
8. **Extension** submits form, confirms success

## Cover Letter Flow

Two-step context/save pattern — Claude writes the letter, not an internal LLM:

1. **Claude calls** `get_cover_letter_context(job_id)` — returns job details, user profile, and any cached cover letter
2. **If cached letter exists**, Claude asks user whether to reuse or regenerate
3. **Claude writes** the cover letter using the context
4. **Claude calls** `save_cover_letter(job_id, text)` — persists the letter text in the application draft
5. **During auto-apply**, Claude uses the saved letter:
   - For **file upload** fields: `file_key="cover_letter"` in `fill_form_fields` (PDF generated on demand)
   - For **textarea** fields: paste the text directly as `value`

## Tailored Resume Flow

Same two-step context/save pattern — Claude tailors the resume, not an internal LLM:

1. **Claude calls** `get_resume_context(job_id)` — returns job details, user profile, raw resume text, available style presets, and any cached tailored resume
2. **If cached resume exists**, Claude asks user whether to reuse or regenerate
3. **Claude parses** the raw resume text into structured sections (header, experience, education, skills, etc.) and tailors content to emphasize relevance to this job
4. **Claude calls** `save_tailored_resume(job_id, sections, preset?, style?)` — validates and persists structured sections in the application draft
5. **Optionally**, Claude calls `get_tailored_resume_preview(job_id)` — renders a preview as plain text + PNG image for Claude to verify formatting
6. **During auto-apply**, the tailored resume is preferred over the static upload:
   - For **file upload** fields: `file_key="resume"` in `fill_form_fields` (PDF rendered from sections on demand)
   - Falls back to static resume if no tailored version exists

### Storage

Cover letter text is stored in `application_drafts.documents.cover_letter`:
```json
{"text": "Dear ...", "generated_at": "2026-02-24T..."}
```

Tailored resume sections are stored in `application_drafts.documents.resume`:
```json
{
  "sections": {"header": {...}, "experience": [...], ...},
  "style": {"font_size_body": "9pt", ...},
  "generated_at": "2026-02-27T..."
}
```

PDFs are ephemeral — rendered on demand from the durable text/sections data:
- **Frontend download**: Backend renders PDF and returns bytes directly (no GCS round-trip)
- **Extension auto-apply**: Backend renders PDF, uploads to GCS (`applications/{user_id}/{job_id}/resume.pdf` or `cover_letter.pdf`), sends signed URL to extension
- GCS lifecycle handles blob expiry; no cleanup needed on status transitions

## WebSocket Handler

Located in `src/melting/infra/extension_websocket.py`.

Handles bidirectional communication between server and extension. All async commands use correlation IDs:

```python
# Server → Extension (via ExtensionConnectionManager.send_message_and_wait)
await conn.websocket.send_json({
    "type": "extract_form",
    "url": "https://jobs.example.com/apply",
    "correlation_id": "uuid-1234"
})

# Extension → Server (routed via correlation_id)
{
    "type": "form_structure",
    "correlation_id": "uuid-1234",
    "found": true,
    "inputs": [...],
    "tab_id": 123,
    "final_url": "https://boards.greenhouse.io/..."
}
```

The `send_message_and_wait()` method on `ExtensionConnectionManager` handles the full lifecycle: registers a `PendingRequest` future, sends the message, and awaits the response with timeout.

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
| `select` | Dropdown with `[{value, text}]` options |
| `radio` | Radio button group with `[{value, text}]` options |
| `checkbox` | Boolean checkbox |
| `button_group` | Toggle buttons (Yes/No, gender, etc.) with `[{value, text}]` options |
| `combobox` | Searchable dropdown (`<div role="combobox">`, options load dynamically) |
| `file` | File upload (resume or cover letter) |
| `textarea` | Multi-line text |

## Draft Persistence

- Drafts saved to `application_drafts` table via `fill_form_fields`
- Labels stored with each field for cross-session matching (selectors change between visits)
- Auto-restored when user returns to form (`draft_restored` flag in `get_form_structure`)
- Cover letter text stored in `documents.cover_letter` within the draft
- Tailored resume sections stored in `documents.resume` within the draft
- Form field values stored in `fields` list (label + value pairs)
- Cleared after successful submission

## Application Snapshot

Read-only view of a submitted or in-progress application, available via `GET /api/tracking/jobs/{id}/snapshot`. Returns:

- **fields**: All form fields that were filled (label, value, type)
- **documents**: Tailored resume and cover letter availability flags

Document PDFs are downloaded separately via dedicated endpoints:
- `GET /api/tracking/jobs/{id}/documents/resume` — tailored resume PDF
- `GET /api/tracking/jobs/{id}/documents/cover-letter` — cover letter PDF
