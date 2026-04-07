# Melting Chrome Extension

Captures jobs from any job board and auto-fills application forms via Claude + MCP.

## What It Does

- **Job Capture**: Extract job title, company, and URL from any job posting page (JSON-LD, OG tags, site-specific DOM extraction, or title parsing). Save to Melting with one click via the in-page panel or popup.
- **Auto-Fill**: When Claude prepares an application draft (resume, cover letter, field values), the extension fills the form on the actual ATS page. Supports text, select, radio, checkbox, combobox, button groups, and file uploads.
- **Form Submission**: Claude can trigger submit and detect success/failure via URL change or DOM mutation.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ Background Service Worker (src/background/)                 │
│   WebSocket ↔ Melting backend                               │
│   Routes commands to content scripts                        │
│   Fetches files (CORS proxy for GCS signed URLs)            │
└──────────────┬──────────────────────────────────────────────┘
               │ chrome.tabs.sendMessage / chrome.runtime.onMessage
┌──────────────▼──────────────────────────────────────────────┐
│ Content Script — ISOLATED world (src/content/)              │
│   Job extraction (capture/)                                 │
│   Form extraction & filling (form/)                         │
│   LinkedIn automation (linkedin/)                           │
│   In-page panel UI (panel.js) — Shadow DOM isolated         │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│ Content Script — MAIN world (content-main.js)               │
│   Exposes window.__melting test API for devtools console     │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│ Popup (popup/)                                              │
│   Connection status, login prompt, dev port config           │
└─────────────────────────────────────────────────────────────┘
```

The background worker maintains a persistent WebSocket to the Melting backend. When Claude calls MCP tools like `get_form_structure` or `fill_form_fields`, the backend sends a WebSocket command to the extension, which routes it to the appropriate content script.

## Build & Dev Setup

```bash
cd extension
npm install
npm run build    # One-time production build → dist/
npm run dev      # Watch mode with inline sourcemaps
```

The build uses esbuild to bundle:
- `src/content/index.js` → `dist/content.js` (IIFE)
- `src/background/index.js` → `dist/background.js` (ESM)

Non-bundled files (`content-main.js`, `popup/`, `manifest.json`) are loaded directly.

## Load in Chrome

1. Go to `chrome://extensions`
2. Enable "Developer mode"
3. Click "Load unpacked" and select the `extension/` directory
4. The extension icon appears in the toolbar

## Testing

- **Dev server**: The extension auto-detects localhost vs production via session cookies. Default dev port is 8000 (configurable in popup under Dev Settings).
- **Console API**: Open devtools on any page and use `window.__melting`:
  ```js
  await __melting.extractJobData()
  await __melting.extractFormFields()
  await __melting.findApplicationForm()
  await __melting.fillFormFields([{selector: "#name", value: "Test"}])
  ```
- **Background worker**: In `chrome://extensions`, click "Inspect views: service worker" to see logs.
- **Debug logging**: Set `DEBUG = true` in `src/content/index.js` or `src/background/connection.js` and rebuild.

## LinkedIn Connect Flow

Sends personalized connection requests on LinkedIn via MCP tool → extension automation.

**Architecture:**
```
MCP (send_linkedin_connect) → Backend → WebSocket → background/linkedin-ops.js → content/linkedin/connect.js → LinkedIn DOM
```

**How it works:**

1. Background script opens the LinkedIn profile URL in a new tab, waits for page load
2. Content script finds the Connect button (direct for 2nd-degree, inside "More" dropdown for 3rd+)
3. Clicks Connect → dialog appears inside shadow DOM (`div#interop-outlet` → `.shadowRoot`)
4. Clicks "Add a note" → fills textarea with the personalized note using native setter (React change detection)
5. Waits for Send button to enable, then clicks it

**Key implementation detail:** LinkedIn renders modal dialogs inside a shadow DOM on `div#interop-outlet`. The content script uses `document.getElementById('interop-outlet').shadowRoot` to reach the dialog. Dialog identification is by heading text containing "invitation" (avoids false matches on video player dialogs).

**Error handling:** Returns descriptive errors for each failure point — no Connect button (1st-degree), already pending invitation, dialog didn't appear, textarea not found, Send button not enabled.

## File Structure

```
extension/
├── manifest.json              # Manifest V3 config
├── esbuild.config.mjs         # Build config (content + background bundles)
├── package.json               # npm scripts: build, dev
├── content-main.js            # MAIN world script (window.__melting test API)
├── popup/
│   ├── popup.html             # Extension popup UI
│   ├── popup.js               # Connection status, dev port config
│   └── popup.css              # Popup styles
├── icons/                     # Extension icons (16, 48, 128)
├── dist/                      # Built bundles (gitignored)
│   ├── background.js
│   └── content.js
└── src/
    ├── background/
    │   ├── index.js            # Service worker entry, event listeners
    │   ├── connection.js       # WebSocket lifecycle, auth, reconnect
    │   ├── messages.js         # Message router (popup + content script msgs)
    │   ├── capture.js          # Job capture + ATS provider detection
    │   ├── form-ops.js         # Form extract/fill/submit command handlers
    │   └── linkedin-ops.js    # LinkedIn connect request handler
    └── content/
        ├── index.js            # Content script entry, message handlers
        ├── panel.js            # In-page panel + mini-button (Shadow DOM)
        ├── capture/
        │   ├── index.js        # Re-exports
        │   ├── job.js          # Job extraction pipeline (JSON-LD → DOM → OG → title)
        │   └── company.js      # Company extraction (placeholder)
        ├── linkedin/
        │   └── connect.js      # LinkedIn connect DOM automation (shadow DOM)
        └── form/
            ├── index.js        # Re-exports
            ├── extractor.js    # Form field discovery, semantic label matching
            └── filler.js       # Form filling, file uploads, submission
```
