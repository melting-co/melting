# Chrome Extension & Auto-Apply

Documentation for Melting's Chrome extension and auto-apply system.

## Overview

Auto-apply is a multi-component system that allows Claude (via MCP tools) to:
1. Open job application pages in Chrome
2. Extract form fields from application forms
3. Fill forms with user data (including resume upload)
4. Submit applications and track status

### Architecture Diagram

```
┌────────────────────────────────────────────────────────────────────────┐
│                         Claude Desktop / MCP Client                     │
│                                                                         │
│  "Apply to this Stripe job"                                            │
│         │                                                               │
│         ▼                                                               │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    MCP Tools (application_tools.py)              │   │
│  │  • get_extension_status    • fill_form_fields                   │   │
│  │  • get_form_structure      • submit_application                 │   │
│  └─────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ HTTP/SSE
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                        Melting Backend (FastAPI)                        │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                  ApplicationManager (application_manager.py)         │  │
│  │  • Orchestrates form extraction, filling, submission              │  │
│  │  • Manages correlation IDs for request/response matching          │  │
│  │  • Resolves file_key="resume" to signed GCS URLs                  │  │
│  │  • Saves drafts to database                                       │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│         │                                                    ▲          │
│         │ send command                                       │          │
│         ▼                                    route responses │          │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │          ExtensionConnectionManager (extension_websocket.py)      │  │
│  │  • WebSocket endpoint: /api/extension/ws                          │  │
│  │  • Session authentication via JWT cookie                          │
│  │  • Ping/pong keepalive (30s interval)                             │
│  │  • Routes messages by type to ApplicationManager                    │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    │ WebSocket (wss://api.melting.live/api/extension/ws)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    Chrome Extension (Manifest V3)                       │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │              Background Service Worker (background.js)            │  │
│  │  • Maintains WebSocket connection to backend                      │  │
│  │  • Reconnects with exponential backoff                            │  │
│  │  • Routes commands to content scripts                             │  │
│  │  • Fetches files (GCS URLs) to avoid CORS in content scripts      │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│         │                                                               │
│         │ chrome.tabs.sendMessage                                       │
│         ▼                                                               │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                  Content Script (content.js)                      │  │
│  │  • Runs in job application page context                           │  │
│  │  • Extracts form fields with semantic label matching              │  │
│  │  • Fills form fields (text, select, radio, checkbox, file)        │  │
│  │  • Clicks submit button and detects outcome                       │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │                    Popup UI (popup.html/js)                       │  │
│  │  • Shows connection status                                        │  │
│  │  • "Check & Auto-Fill" button for draft restoration               │  │
│  │  • Dev port configuration for local development                   │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Extension Components

### Manifest (manifest.json)

```json
{
  "manifest_version": 3,
  "name": "Melting Auto-Apply",
  "version": "0.2.0",
  "permissions": ["storage", "activeTab", "cookies", "tabs", "scripting"],
  "host_permissions": [
    "https://melting.live/*",
    "https://api.melting.live/*",
    "http://localhost/*",
    "https://boards.greenhouse.io/*",
    "https://jobs.lever.co/*",
    "https://jobs.ashbyhq.com/*",
    "<all_urls>"
  ]
}
```

**Key permissions:**
- `cookies`: Read session_id cookie for WebSocket authentication
- `tabs`: Create/update tabs for form extraction
- `scripting`: Inject content scripts dynamically
- `<all_urls>`: Access any job application page

### Background Service Worker (background.js)

Responsibilities:
- **WebSocket connection management** with exponential backoff reconnection
- **Cookie-based authentication** using the same session as web app
- **Command routing** to content scripts via `chrome.tabs.sendMessage`
- **File fetching** from GCS signed URLs (content scripts can't due to CORS)

Key functions:
```javascript
connect()              // Establish WebSocket, authenticate via session cookie
handleExtractForm()    // Open tab, wait for load, route to content script
handleFillForm()       // Fetch files, send to content script
handleSubmitForm()     // Route submit command to content script
handleCheckAndFillDraft()  // Popup button: restore saved draft
```

**Connection states:**
- `disconnected`: Not connected
- `connecting`: Attempting connection
- `connected`: Authenticated and ready
- `not_logged_in`: No session cookie found
- `session_expired`: JWT token expired
- `error`: Connection failed (will retry)

### Content Script (content.js)

Runs in the context of job application pages. Handles:

**Form extraction:**
- Top-down semantic label matching (handles modern ATS forms)
- Radio/checkbox question detection via visual proximity
- Hidden file inputs inside styled dropzones
- Apply button detection and navigation

**Form filling:**
- Text inputs (with React/Vue event dispatch)
- Select dropdowns (by value or text)
- Radio buttons and checkboxes
- File uploads via DataTransfer API

**Submission:**
- Submit button detection
- Outcome detection (URL change, success/error messages, form disappearance)
- 5-second timeout for outcome determination

### Popup UI (popup.html/js/css)

User-facing interface showing:
- Connection status (connected/disconnected/not logged in)
- User email when connected
- "Check & Auto-Fill" button for draft restoration
- Dev port setting (for local development)

---

## MCP Tools

Located in `src/melting/mcp_server/tools/application_tools.py`

### get_extension_status

Check if the Chrome extension is connected.

```python
@mcp.tool
async def get_extension_status(user_id: str) -> ExtensionStatusResult:
    """
    Returns:
        connected: Whether extension is connected
        error: Helpful message if not connected
    """
```

### get_form_structure

Open a job's application page and extract form fields.

```python
@mcp.tool
async def get_form_structure(
    job_id: str,  # UUID of tracked job
    user_id: str,
) -> FormExtractionResult:
    """
    Returns:
        found: Whether a form was found
        fields: List of {selector, type, label, options, required}
        submit_button: {selector, text}
        tab_id: Chrome tab ID for subsequent operations
        navigated: Whether Apply button was clicked
        final_url: Actual form URL (may differ from job listing)
        draft_restored: Whether saved draft was auto-filled
    """
```

### fill_form_fields

Fill form fields in an open tab.

```python
@mcp.tool
async def fill_form_fields(
    job_id: str,
    tab_id: int,  # From get_form_structure
    fields: List[FormFieldValue],  # [{selector, value, file_key?, label?}]
    user_id: str,
) -> FormFillResult:
    """
    Field types:
    - Text: {"selector": "#name", "value": "John", "label": "Full name"}
    - Select: {"selector": "#country", "value": "US", "label": "Country"}
    - File: {"selector": "#resume", "file_key": "resume", "label": "Resume"}

    Returns:
        success: True if all fields filled
        results: Per-field {selector, success, error?}
        draft_saved: Whether draft was persisted
    """
```

### submit_application

Submit a filled application form.

```python
@mcp.tool
async def submit_application(
    job_id: str,
    tab_id: int,
    user_id: str,
) -> SubmitResult:
    """
    Returns:
        success: True if submitted
        confirmation_url: URL of confirmation page (on success)
        error: Error message (on failure)
    """
```

---

## WebSocket Protocol

### Connection Endpoint

```
Production: wss://api.melting.live/api/extension/ws?token=<jwt>
Development: ws://localhost:8000/api/extension/ws?token=<jwt>
```

### Authentication

1. Extension reads `session_id` cookie from melting.live domain
2. Passes JWT token as query parameter
3. Backend validates JWT, returns `authenticated` message

### Message Types

**Backend → Extension:**

| Type | Purpose | Payload |
|------|---------|---------|
| `authenticated` | Connection confirmed | `{user_email}` |
| `ping` | Keepalive | `{}` |
| `extract_form` | Extract form fields | `{url, correlation_id}` |
| `fill_form` | Fill form fields | `{tab_id, correlation_id, fields}` |
| `submit_form` | Submit application | `{tab_id, correlation_id}` |
| `draft_result` | Draft check response | `{correlation_id, has_draft, draft?}` |

**Extension → Backend:**

| Type | Purpose | Payload |
|------|---------|---------|
| `ready` | Extension initialized | `{}` |
| `pong` | Keepalive response | `{}` |
| `form_structure` | Extraction result | `{correlation_id, found, inputs, submit_button, tab_id, ...}` |
| `fill_result` | Fill result | `{correlation_id, success, results}` |
| `submit_result` | Submit result | `{correlation_id, success, confirmation_url?, error?}` |
| `check_draft` | Request draft | `{correlation_id, url}` |

### Close Codes

| Code | Meaning | Action |
|------|---------|--------|
| `4001` | Not authenticated | User needs to log in |
| `4002` | Session expired | User needs to log in again |

---

## ApplicationManager

Located in `src/melting/core/application_manager.py`

### Responsibilities

1. **Orchestration**: Coordinates MCP tools → WebSocket → Extension
2. **Correlation**: Matches requests with async extension responses
3. **File resolution**: Converts `file_key="resume"` to signed GCS URLs
4. **Draft persistence**: Saves/loads form drafts to database
5. **Status updates**: Updates job status on submission success/failure

### Key Methods

```python
class ApplicationManager:
    async def get_extension_status(user_id) -> dict
    async def extract_form_structure(user_id, job_id, timeout=60) -> dict
    async def fill_form_fields(user_id, job_id, tab_id, fields, timeout=60) -> dict
    async def get_draft_for_url(user_id, url) -> dict | None
    async def submit_application(user_id, job_id, tab_id, timeout=60) -> dict
```

### Request/Response Flow

```python
# Simplified flow in extract_form_structure:
correlation_id = uuid.uuid4()
command = {"type": "extract_form", "url": url, "correlation_id": correlation_id}

# Create future for response
future = asyncio.Future()
self._pending_responses[correlation_id] = future

# Send via WebSocket
await conn.websocket.send_json(command)

# Wait for response (handle_response sets the future result)
response = await asyncio.wait_for(future, timeout=60)
```

---

## Database Schema

### Job Tracking Table (relevant fields)

```sql
-- Auto-apply state
application_state VARCHAR(20),     -- 'draft', 'submitted', 'failed'
application_draft JSONB,           -- {fields: [...], filled_at: timestamp}
application_error TEXT,            -- Error message on failure
application_submitted_at TIMESTAMP,
form_url TEXT,                     -- Final form URL (may differ from application_url)
```

### Application States

| State | Meaning |
|-------|---------|
| `NULL` | Not started |
| `draft` | Form filled, not submitted |
| `submitted` | Successfully submitted |
| `failed` | Submission failed |

### Draft Structure

```json
{
  "fields": [
    {"selector": "#first_name", "value": "John", "label": "First name"},
    {"selector": "#email", "value": "john@example.com", "label": "Email"},
    {"selector": "#resume", "file_key": "resume", "label": "Resume/CV"}
  ],
  "filled_at": "2026-02-03T08:30:00Z"
}
```

---

## End-to-End Flow

### 1. Form Extraction

```
User: "Apply to the Stripe job"

Claude:
1. get_extension_status() → {connected: true}
2. get_form_structure(job_id="abc123")
   │
   ├─ Backend:
   │   ├─ Look up job.application_url
   │   ├─ Verify job is tracked by user
   │   └─ Send extract_form via WebSocket
   │
   ├─ Extension (background.js):
   │   ├─ Create new tab with URL
   │   ├─ Wait for page load
   │   └─ Send extract_form to content script
   │
   └─ Extension (content.js):
       ├─ Find Apply button (if exists)
       ├─ Navigate or click Apply
       ├─ Extract all form fields
       └─ Return {found, inputs, submit_button, tab_id}

Result: Claude sees form fields with labels, types, options
```

### 2. Form Filling

```
Claude:
3. fill_form_fields(job_id, tab_id, fields=[...])
   │
   ├─ Backend:
   │   ├─ Resolve file_key="resume" → signed GCS URL
   │   └─ Send fill_form via WebSocket
   │
   ├─ Extension (background.js):
   │   ├─ Fetch file from GCS URL → base64
   │   └─ Send to content script
   │
   └─ Extension (content.js):
       ├─ Fill text/select/radio/checkbox fields
       ├─ Set file input via DataTransfer API
       └─ Return {success, results}

Result: Form is filled, draft saved to database
```

### 3. Submission

```
Claude: "Ready to submit?"
User: "Yes"

Claude:
4. submit_application(job_id, tab_id)
   │
   ├─ Backend:
   │   ├─ Check not already applied
   │   └─ Send submit_form via WebSocket
   │
   └─ Extension (content.js):
       ├─ Find and click submit button
       ├─ Watch for URL change / success message / errors
       └─ Return {success, confirmation_url or error}

Result:
- On success: status='applied', application_state='submitted'
- On failure: application_state='failed', error stored
```

### 4. Draft Restoration

When user returns to a form URL later:

```
User clicks "Check & Auto-Fill" in extension popup

Extension (popup.js):
1. Get current tab URL
2. Send check_and_fill_draft to background.js

Extension (background.js):
1. Extract current form structure (for fresh selectors)
2. Query backend for draft: {type: "check_draft", url}
3. Match draft fields to current form fields by label
4. Fill form with matched values

Result: Previously saved answers are restored
```

---

## Local Development & Testing

### Setup

1. Start dev server with MCP dev mode:
   ```bash
   MCP_USER_ID=<your-user-id> ./scripts/run_dev_server.sh --mcp-dev
   ```

2. Load extension in Chrome:
   - Go to `chrome://extensions`
   - Enable "Developer mode" (top right)
   - Click "Load unpacked"
   - Select `extension/` directory

3. Set dev port in extension popup (default: 8000)

4. Log into Melting at http://localhost:8000

5. Extension should connect automatically

### Enable Debug Logging

The extension has verbose logging disabled by default. To enable it during development:

```javascript
// extension/background.js (line 15)
const DEBUG = true;

// extension/content.js (line 9)
const DEBUG = true;

// extension/content-main.js (line 10)
const DEBUG = true;
```

This enables `debugLog()` calls which output to the browser console with the `[Melting]` prefix.

**What gets logged:**
- WebSocket connection state changes
- Form extraction results
- Field matching details
- Command handling
- File upload processing

**What always logs (even with DEBUG=false):**
- Errors via `console.error`
- Warnings via `console.warn`

### Viewing Logs

| Component | How to View |
|-----------|-------------|
| Backend | `logs/server.log` |
| Background Script | Chrome DevTools → `chrome://extensions` → "Service Worker" link |
| Content Script | DevTools on application page (F12) → Console → filter by `[Melting]` |
| Popup | Right-click popup → Inspect |

### Main World Testing

Test functions available via `window.__melting`:
```javascript
await __melting.extractFormFields()
await __melting.findApplicationForm()
await __melting.findApplyButton()
await __melting.findSubmitButton()
await __melting.fillFormFields([{selector, value}])
```

### Reloading After Changes

- **background.js changes**: Click the refresh icon on the extension card at `chrome://extensions`
- **content.js changes**: Refresh the web page
- **manifest.json changes**: Click refresh icon, then refresh web pages

### Common Issues

**Extension not connecting:**
- Check user is logged into Melting (session_id cookie exists)
- Check dev port matches server port
- Check WebSocket URL in Network tab

**"Not logged in" status:**
- Ensure you're logged into the web app
- Check that session cookie exists for localhost

**Form not extracting:**
- Check content script loaded (console shows "[Melting] Content script loaded")
- Page may have Cloudflare protection (wait for full load)
- Form may be in iframe (not supported yet)

**Content script not injecting:**
- Verify the page URL matches manifest.json patterns
- Check for CSP errors in console
- Try refreshing the page

**File upload failing:**
- Check GCS signed URL is valid (test in browser)
- Check file input accepts the file type
- Some forms use custom upload components (may need specific handling)

**WebSocket disconnects:**
- Check backend server is running
- Look for errors in service worker console
- Verify CORS/WebSocket settings in backend

---

## Deployment

### Backend

The WebSocket endpoint is part of the main FastAPI application:
```python
# main.py
app.add_websocket_route("/api/extension/ws", extension_websocket_handler)
```

Production URL: `wss://api.melting.live/api/extension/ws`

### Chrome Extension

**Building for production:**
1. Update version in `manifest.json`
2. Zip the `extension/` directory
3. Submit to Chrome Web Store

**Chrome Web Store submission checklist:**
- [ ] Icons: 16x16, 48x48, 128x128 PNG
- [ ] Privacy policy URL
- [ ] Description (up to 132 characters for short, longer for detailed)
- [ ] Screenshots
- [ ] Categories and permissions justification

---

## Security Considerations

1. **Authentication**: Extension uses same JWT session as web app
2. **CORS**: GCS files fetched by background script (not content script)
3. **Permissions**: Extension requests `<all_urls>` to work on any ATS
4. **Data flow**: User data never leaves Melting servers except to fill forms
5. **Duplicate prevention**: Backend prevents applying twice to same job
