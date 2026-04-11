# Chrome Extension

Located in `extension/`. See also `extension/README.md` for build/dev setup.

## Architecture

```
Claude (MCP) → Backend WebSocket → Background Worker → Content Script → Page DOM
                                       ↕
                                    Popup UI
```

Two content scripts run on every page:
- **ISOLATED world** (`dist/content.js`): All real logic — job extraction, form ops, panel UI
- **MAIN world** (`content-main.js`): Exposes `window.__melting` test API for devtools console, communicates with isolated script via `window.postMessage`

## Key Files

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

The panel is draggable (header is the drag handle). Position persists via `chrome.storage.local`.

---

## WebSocket Protocol

### Connection Flow

Located in `src/background/connection.js`.

1. On service worker start, `connect()` is called
2. Reads `session_id` cookie — checks production (`melting.live`) first, then localhost (backend port + Vite dev port)
3. Opens WebSocket: `wss://melting.live/api/extension/ws?token=<session_id>` (prod) or `ws://localhost:<port>/api/extension/ws?token=<session_id>` (dev)
4. On open, sends `{ type: "ready" }`
5. Backend responds with `{ type: "authenticated", user_email: "..." }`
6. State becomes `connected`, popup shows green indicator

**Reconnection**: Exponential backoff `[1s, 2s, 4s, 8s, 16s, 30s]`, resets on successful connect.

**Cookie watching**: `chrome.cookies.onChanged` listener detects logout (cookie removed → disconnect) and login (cookie added → auto-connect).

**Close codes**: `4001` = not authenticated (show login), `4002` = session expired.

### Message Types

All messages include a `correlation_id` for async request/response matching.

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

### WebSocket Handler (Backend)

Located in `src/melting/infra/extension_websocket.py`. The `send_message_and_wait()` method on `ExtensionConnectionManager` handles the full lifecycle: registers a `PendingRequest` future keyed by `correlation_id`, sends the message, and awaits the response with timeout.

---

## Auto-Apply Flow

1. **Claude calls** `get_form_structure(job_id)` → extension opens job URL, extracts form fields
2. **Claude calls** `fill_form_fields(job_id, tab_id, fields)` → extension fills form
3. **Claude calls** `submit_application(job_id, tab_id)` → extension submits, confirms success

For form extraction and filling details, see [extension-form-extraction.md](extension-form-extraction.md).

## Field Types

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
- Form field values stored in `fields` list (label + value pairs)
- Cleared after successful submission
- Cover letter and resume documents stored in draft — see [document-generation.md](document-generation.md)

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
3. Log in at the frontend URL (default `localhost:5174`, or `melting.live`)
4. Extension auto-connects via session cookie
5. Use MCP tools via Claude or test via `window.__melting` in devtools

### Debug

- **Extension logs**: Chrome DevTools → service worker console (click "Inspect views" in `chrome://extensions`)
- **Content script logs**: Regular page devtools console (set `DEBUG = true` in `src/content/index.js`)
- **Server logs**: `logs/server.log`
- **WebSocket messages**: Logged at DEBUG level on both sides
- **Dev port**: Configurable in popup under "Dev Settings" (default 8000)
