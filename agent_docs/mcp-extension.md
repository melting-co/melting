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
| LinkedIn | send_linkedin_connect | LinkedIn connect requests via extension |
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
│   ├── linkedin_tools.py    # LinkedIn connect via extension
│   ├── outreach_tools.py
│   └── user_tools.py
└── models/             # Response models
```

## Chrome Extension

Located in `extension/`. See also `extension/README.md` for build/dev setup.

### Architecture

```
Claude (MCP) → Backend WebSocket → Background Worker → Content Script → Page DOM
                                       ↕
                                    Popup UI
```

Two content scripts run on every page:
- **ISOLATED world** (`dist/content.js`): All real logic — job extraction, form ops, panel UI
- **MAIN world** (`content-main.js`): Exposes `window.__melting` test API for devtools console, communicates with isolated script via `window.postMessage`

### Key Extension Files

| File | Purpose |
|------|---------|
| `manifest.json` | Manifest V3 — permissions, content script registration |
| `src/background/index.js` | Service worker entry — registers message listener, connects WebSocket |
| `src/background/connection.js` | WebSocket lifecycle: connect, auth, reconnect (exponential backoff), send/receive |
| `src/background/messages.js` | Unified message router — dispatches `chrome.runtime.onMessage` by `message.type` |
| `src/background/capture.js` | Job capture handlers (`captureInit`, `captureSubmit`), ATS provider detection, draft checking |
| `src/background/form-ops.js` | Form command handlers (`extract_form`, `fill_form`, `submit_form`), draft auto-fill, file fetching |
| `src/content/index.js` | Content script entry — wires message handlers, shows mini-button, auto-checks for drafts |
| `src/content/panel.js` | In-page panel + mini-button — Shadow DOM isolated, Save Job + Auto-Fill tabs |
| `src/content/capture/job.js` | Job extraction pipeline (JSON-LD → site DOM → OG tags → title parsing) |
| `src/content/capture/company.js` | Company extraction (placeholder) |
| `src/content/form/extractor.js` | Form field discovery — semantic label matching, button groups, comboboxes |
| `src/content/form/filler.js` | Form filling — text, select, radio, checkbox, combobox, file upload, submission |
| `content-main.js` | MAIN world script — `window.__melting` devtools API |
| `popup/popup.{html,js,css}` | Extension popup — connection status, login prompt, dev port config |

---

## Job Extraction Pipeline

Located in `src/content/capture/job.js`. Pure extraction functions with no Chrome API calls.

The pipeline tries each tier in order and returns the first that produces data:

### Tier 1: JSON-LD (`extractJsonLdJobPosting`)

Parses all `<script type="application/ld+json">` tags looking for `@type: "JobPosting"`. Handles `@graph` arrays. Extracts:
- `title` from `item.title`
- `company` from `item.hiringOrganization.name`
- `company_domain` from `item.hiringOrganization.sameAs` (parsed as URL, `www.` stripped)

Works for most ATS platforms (Greenhouse, Lever, Ashby, Workable, etc.) since they embed structured data.

### Tier 1b: Site-Specific DOM Extraction (`extractFromSiteDom`)

Dispatcher function that routes to per-site extractors based on `window.location.hostname`. Used for sites where JSON-LD is missing, incomplete, or unreliable.

Current extractors:

| Site | Function | Why custom handling is needed |
|------|----------|------------------------------|
| LinkedIn | `extractLinkedInDom()` | Search result pages lack JSON-LD; title is just "Job Title \| LinkedIn". Must scrape `.job-details-jobs-unified-top-card__job-title` and company link elements with multiple selector fallbacks. |
| ZenSearch | `extractZenSearchDom()` | SPA with static title "Jobs \| Zen", no JSON-LD or OG tags. Data lives in `[data-sentry-component="TitleAndCompanyTopLevel"]` with `.zen-h3`/`.zen-h4` children. |
| Wellfound | `extractWellfoundDom()` | Has JSON-LD but SPA may not have it rendered yet; title includes location suffix. Clean data from `h1.inline` (title) and `h3.inline` (company). |

### Tier 2: OG Tags + Title Parsing (`extractFromOgTags`)

Reads `<meta property="og:title">` and `document.title`. Prefers `document.title` (often more complete — e.g., Greenhouse has "Job Application for X at Y" vs OG title "X - Department"). Falls back to OG title. Both are run through `parseJobTitle()`.

### Tier 3: Title Fallback (`extractFromTitle`)

Last resort — runs `document.title` through `parseJobTitle()` only.

### `parseJobTitle` Patterns

Regex patterns tried in order (first match wins):

| # | Pattern | Example |
|---|---------|---------|
| 1 | `Job Application for X at Y` | Greenhouse apply pages |
| 2 | `X at Y \| Z` or `X at Y • Z` | Wellfound ("Engineer at Acme • SF \| Wellfound") |
| 3 | `X \| Y \| Z` | LinkedIn ("Software Engineer \| Opal \| LinkedIn") |
| 4 | `X @ Y` | Some job boards |
| 5 | `X - Y` | Generic ("Builder (Staff) - Neon") |
| fallback | entire title as job title | Company left empty |

---

## How to Add a New Site-Specific Extractor

When a site's JSON-LD/OG/title data is missing or unreliable, add a custom DOM extractor:

### Step 1: Write the extractor

In `src/content/capture/job.js`, add a function in the "Site-specific DOM extractors" section:

```javascript
/** <SiteName>: <why generic extraction fails>. */
function extract<SiteName>Dom() {
  const title = document.querySelector("<selector>")?.textContent?.trim() || "";
  const company = document.querySelector("<selector>")?.textContent?.trim() || "";
  if (title && company) return { title, company, company_domain: null };
  return null;  // Fall through to tier 2
}
```

### Step 2: Register in the dispatcher

Add a hostname check in `extractFromSiteDom()`:

```javascript
function extractFromSiteDom() {
  const hostname = window.location.hostname;
  // ... existing checks ...
  if (hostname.includes("newsite.com")) return extractNewSiteDom();
  return null;
}
```

### Step 3: Add ATS provider mapping

In `src/background/capture.js`, add the hostname to `ATS_PROVIDERS`:

```javascript
const ATS_PROVIDERS = {
  // ... existing entries ...
  "newsite.com": "newsite",
  "www.newsite.com": "newsite",
};
```

The provider string is sent to the backend with captured jobs for analytics and ATS-specific handling.

### Step 4: Rebuild

```bash
cd extension && npm run build
```

Then reload the extension in `chrome://extensions`.

---

## Panel System

Located in `src/content/panel.js`.

### Shadow DOM Isolation

The panel and mini-button are each wrapped in a `<div>` with a **closed** Shadow DOM (`attachShadow({ mode: "closed" })`). This prevents host page CSS from affecting the panel and vice versa. All styles are injected as `<style>` elements inside the shadow root.

### Mini-Button → Panel Flow

1. On every HTTP page (except `melting.live` and iframes), `showMiniButton()` creates a floating Melting logo button in the bottom-right corner.
2. Clicking the mini-button:
   - Hides the mini-button
   - Creates the panel (or shows it if already created)
   - Sends `panel_init` to background worker (waits for WebSocket connection, checks for draft at current URL)
   - Simultaneously runs `extractJobData()` to pre-fill the Save Job form
3. Panel response from background populates connection status and draft availability.

### URL Change Detection

SPAs like LinkedIn change the URL via `pushState` without full page reloads. While the panel is open, a 500ms interval polls `location.href`. When the URL changes:

1. Re-runs `extractJobData()` and updates the Save Job form with new title/company
2. Sends `panel_init` to background to re-check for drafts at the new URL
3. Updates the Auto-Fill tab accordingly

The watcher starts when the panel DOM is created and stops when `hideMeltingPanel()` is called. No overhead when the panel is closed.

### Save Job Tab vs Auto-Fill Tab

The panel has two tabs (tab bar only shows when a draft exists):

**Save Job tab** — Modes: `extracting` → `form` → `saving` → `success`/`duplicate`/`error`
- Shows extracted job title + company in editable inputs
- "Save to Melting" sends `captureSubmit` to background → backend via WebSocket `capture_job`
- Two entry paths populate the Save Job form differently:
  - **Mini-button click** (`openPanelWithCapture`): runs extraction immediately, sets `mode: "form"` with data
  - **Auto-draft-check** (page load finds draft): opens on Auto-Fill tab, Save Job stays at `mode: "extracting"`. Extraction runs **on demand** when the user switches to the Save Job tab.

**Auto-Fill tab** — Modes: `draft_found` → `filling` → `filled` → `marking` → `applied`
- Shows when a draft exists for the current URL
- "Auto-Fill" sends `check_and_fill_draft` to background → extracts current form → fetches draft → matches fields by label → fills
- "Mark as Applied" sends `mark_as_applied` → backend `form_submitted`

### State Management

`meltingPanelState` is a module-level object with per-tab shallow merge semantics:

```javascript
{
  connected: null | true | false,
  activeTab: "save_job" | "auto_fill",
  hasDraft: boolean,
  saveJob: { mode, title, company, url, jobId, error },
  autoFill: { mode, jobId, jobTitle, companyName, error },
}
```

`showMeltingPanel(data)` accepts partial state — `saveJob` and `autoFill` sub-objects are merged independently so callers can update one tab without losing the other. Also handles backward-compatible flat state from `show_melting_panel` messages (auto-fill flow from background).

The panel is draggable (header is the drag handle). Position persists via `chrome.storage.local`.

---

## WebSocket Protocol

### Connection Flow

Located in `src/background/connection.js`.

1. On service worker start, `connect()` is called
2. Reads `session_id` cookie — checks production (`melting.live`) first, then localhost (backend port + Vite dev port 5174)
3. Opens WebSocket: `wss://melting.live/api/extension/ws?token=<session_id>` (prod) or `ws://localhost:<port>/api/extension/ws?token=<session_id>` (dev)
4. On open, sends `{ type: "ready" }`
5. Backend responds with `{ type: "authenticated", user_email: "..." }`
6. State becomes `connected`, popup shows green indicator

**Reconnection**: Exponential backoff `[1s, 2s, 4s, 8s, 16s, 30s]`, resets on successful connect.

**Cookie watching**: `chrome.cookies.onChanged` listener detects logout (cookie removed → disconnect) and login (cookie added → auto-connect).

**Close codes**: `4001` = not authenticated (show login), `4002` = session expired.

### Message Types

All messages include a `correlation_id` for async request/response matching. The backend sends a command, stores a `PendingRequest` future keyed by `correlation_id`, and awaits the response. The extension routes responses back via the same `correlation_id`.

**Backend → Extension:**

| Message Type | Description |
|---------|-------------|
| `authenticated` | Connection confirmed, includes `user_email` |
| `ping` | Keepalive (extension responds with `pong`) |
| `command` | Generic command (`navigate`, `get_page_info`) |
| `extract_form` | Open URL in new tab, extract form fields |
| `fill_form` | Fill form fields in existing tab with provided values |
| `submit_form` | Click submit button and detect outcome |

**Extension → Backend:**

| Message Type | Description |
|---------|-------------|
| `ready` | Sent on WebSocket open |
| `pong` | Response to `ping` |
| `capture_job` | Save a captured job (from popup/panel) |
| `check_draft` | Check for saved draft at a URL |
| `form_structure` | Response to `extract_form` with field data |
| `fill_result` | Response to `fill_form` with per-field results |
| `submit_result` | Response to `submit_form` with outcome |
| `form_submitted` | User clicked "Mark as Applied" |

---

## Form Extraction & Filling

### Form Field Extraction (`extractor.js`)

#### Universal Semantic Label Matching

The extractor uses **top-down semantic label matching** to handle modern ATS forms where:
- File inputs are hidden inside styled dropzones
- Radio button questions are far from the actual inputs
- Multiple identical inputs are only distinguishable by visual proximity to labels

**Algorithm** (`matchInputsToLabels`):
1. **Find label candidates**: Scan all text elements (`label`, `span`, `div`, `p`, `legend`, headings) in the container. Filter by visibility, length (1-100 chars), and exclude button-like text.
2. **Collect functional inputs**: All `input`, `select`, `textarea` excluding hidden/submit. Use `getInputVisibleRect()` to find the visible bounding box (walks up DOM for hidden file inputs).
3. **Score all pairs**: For each (input, label) pair, compute a proximity score:
   - Visual proximity (closer = higher, max 100 pts at distance 0)
   - Label above input: +25 pts
   - Label left of input, same row: +20 pts
   - Explicit `<label for="id">` match: +200 pts (definitive)
   - Same container (fieldset, form-group, etc.): +20 pts
   - Same vertical column: +10 pts
   - Penalties: label below input (-40), label far right (-30), distance > 300px (-20)
4. **Greedy assignment**: Sort pairs by score descending, assign best available label to each input (no duplicates).

**Explicit label fallbacks** (`getExplicitLabel`): Before proximity matching, checks `<label for="id">`, parent `<label>`, `aria-label`, `aria-labelledby`.

#### Button Groups

Detected when a `<div>` or `<span>` contains 2-6 `<button>` children with short text (not submit-like). Extracted as `type: "button_group"` with options from button text content. Common for Yes/No toggle questions in Ashby, Greenhouse.

#### Comboboxes

Two sources:
1. `<input role="combobox">` — detected by `getFieldType()`
2. `<div role="combobox">` — found by `extractNonInputComboboxes()` scanning for `[role="combobox"]` elements that aren't regular inputs

Options are extracted by opening the dropdown (click/focus + wait), reading `[role="option"]` elements from the associated `[role="listbox"]` (found via `aria-controls`/`aria-owns` or DOM search).

#### Apply Button Detection

`findApplyButton()` searches for links/buttons with apply-related text ("Apply", "Apply Now", etc.) when no form is found on the page. Returns the URL so the background worker can navigate to the application form.

### Form Filling (`filler.js`)

#### Fill Flow

1. **Wait 400ms** for React/framework hydration (`FILL_START_DELAY_MS`)
2. **Snapshot** current form fields (for conditional field detection later)
3. **Fill each field** by type:
   - **text/email/tel/textarea**: Uses native value setter (`HTMLInputElement.prototype.value.set`) to work with React controlled components. Fires `focus`/`focusin` → set value → `input`/`change` events → `blur`/`focusout` to mark field as "touched" for form libraries.
   - **select**: Progressive matching — exact value → case-insensitive value → exact text → case-insensitive text → partial text. Reports available options on failure.
   - **radio**: Progressive matching — field label → exact value (only if values are unique) → case-insensitive value → label text → partial matches. Clicks `<label for="id">` first (most reliable for Ashby), falls back to visible wrapper, then input directly.
   - **checkbox**: Single (true/false) or group (array of label texts to check). Finds checkboxes by `name`, matches by label text or value.
   - **button_group**: Finds matching button by text (exact → case-insensitive → partial), clicks it, verifies via `aria-pressed`/`aria-checked`/active class.
   - **combobox**: Opens dropdown via mouse events, types value using native setter, polls for `[role="option"]` elements (up to 2s), clicks best match.
   - **file**: Background worker fetches file from GCS signed URL, converts to base64, passes to content script. Content script creates `File` object via `DataTransfer` API, sets `input.files`, dispatches events.
4. **Wait 1500ms** for conditional fields (`CONDITIONAL_FIELD_DETECT_DELAY_MS`) — many forms show/hide fields based on answers (e.g., "Other" text box, sponsorship visa type)
5. **Re-extract** fields and report any new ones as `new_fields` in the response

#### Draft Auto-Fill (`handleCheckAndFillDraft` in `form-ops.js`)

When a user visits a page with a saved draft:

1. Extract current form structure (follows `apply_button_url` redirects, up to 3 hops)
2. Query backend for draft at this URL (sends both actual and original URL for matching)
3. Match draft fields to current form fields **by label** (selectors are session-specific and stale across visits). Uses `normalizeLabel()` to strip whitespace, lowercase, remove `*:?` markers. File inputs matched by type uniqueness as fallback.
4. Process file fields (background fetches URLs → base64)
5. Send fill command to content script
6. On success, show panel with "Mark as Applied" button

### Form Submission (`submitForm` in `filler.js`)

1. Find submit button via `findSubmitButton()`
2. Click the button
3. Detect outcome (5s timeout) by watching for:
   - URL change (navigation to confirmation page)
   - Success DOM elements (classes containing "success"/"thank"/"confirmation" with matching text)
   - Error DOM elements (classes containing "error"/"invalid" with meaningful text)
4. Timeout fallback checks: form disappeared, submit button disabled, success text in body

---

## Auto-Apply Flow

1. **Claude calls** `get_form_structure(job_id)`
2. **MCP server** sends WebSocket command to extension
3. **Extension** opens job URL in new tab, extracts form fields (follows apply button redirects)
4. **Returns** field structure to Claude
5. **Claude calls** `fill_form_fields(job_id, tab_id, fields)`
6. **Extension** fills form with user data (background fetches files, content script fills DOM)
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

---

## WebSocket Handler (Backend)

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

---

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

## LinkedIn Connect Flow

Automates LinkedIn connection requests via the Chrome extension.

### Architecture

```
MCP (send_linkedin_connect) → linkedin_manager → WebSocket → linkedin-ops.js → connect.js → LinkedIn DOM
```

### Workflow

1. **MCP Tool** (`send_linkedin_connect`): Takes contact_id, linkedin_url, message (300 char max)
2. **LinkedIn Manager**: Validates URL, checks contact is tracked, verifies extension connected
3. **Background Script** (`linkedin-ops.js`): Opens profile tab, waits for load, dispatches to content script
4. **Content Script** (`connect.js`): DOM automation — finds Connect, clicks through dialog, fills note, sends

### Shadow DOM

LinkedIn renders modal dialogs inside `div#interop-outlet` → `.shadowRoot`. The content script queries shadow root first, then falls back to main document. Dialog identification is by heading text containing "invitation".

### Connect Button Location

| Degree | Location | Selector |
|--------|----------|----------|
| 1st | N/A (already connected) | — |
| 2nd | Direct link in main | `a[aria-label="Invite {name} to connect"]` |
| 3rd+ | Inside "More" dropdown | `a[role="menuitem"]` text="Connect" |

### Error Handling

| Error | Meaning |
|-------|---------|
| Invitation already pending | Connect request was already sent |
| No Connect button found | 1st-degree connection or invalid profile |
| Connect dialog did not appear | DOM changed or slow load |
| Send button not found or did not enable | Note may not have been entered correctly |

### Key Files

| File | Purpose |
|------|---------|
| `src/melting/mcp_server/tools/linkedin_tools.py` | MCP tool definition |
| `src/melting/core/linkedin_manager.py` | Business logic, validation |
| `extension/src/background/linkedin-ops.js` | Tab management, WebSocket handler |
| `extension/src/content/linkedin/connect.js` | DOM automation, shadow DOM traversal |

---

## Development

### Test Extension Locally

1. `cd extension && npm install && npm run build`
2. Load unpacked extension in Chrome (`chrome://extensions`, Developer mode)
3. Log in at `localhost:5174` (or `melting.live`)
4. Extension auto-connects via session cookie
5. Use MCP tools via Claude or test via `window.__melting` in devtools

### Debug

- **Extension logs**: Chrome DevTools → service worker console (click "Inspect views" in `chrome://extensions`)
- **Content script logs**: Regular page devtools console (set `DEBUG = true` in `src/content/index.js`)
- **Server logs**: `logs/server.log`
- **WebSocket messages**: Logged at DEBUG level on both sides
- **Dev port**: Configurable in popup under "Dev Settings" (default 8000)
