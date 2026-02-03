# Extension Local Testing

Guide for testing and debugging the Chrome extension locally.

---

## Enable Debug Logging

The extension has verbose logging disabled by default. To enable it during development:

**Set `DEBUG = true` in any of these files:**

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

---

## Viewing Logs

### Background Script (Service Worker)
1. Go to `chrome://extensions`
2. Find "Melting" extension
3. Click "Service Worker" link under "Inspect views"
4. Console tab shows background.js logs

### Content Script
1. Open DevTools on the job application page (F12)
2. Console tab shows content.js logs
3. Filter by `[Melting]` to see only extension logs

### Main World Script
1. Same as content script - logs appear in page's DevTools console
2. Test functions available via `window.__melting`:
   ```javascript
   await __melting.extractFormFields()
   await __melting.findApplicationForm()
   await __melting.findApplyButton()
   await __melting.findSubmitButton()
   await __melting.fillFormFields([{selector, value}])
   ```

---

## Loading the Extension

1. Go to `chrome://extensions`
2. Enable "Developer mode" (top right)
3. Click "Load unpacked"
4. Select the `extension/` directory
5. Extension icon appears in toolbar

### Reloading After Changes

- **background.js changes**: Click the refresh icon on the extension card
- **content.js changes**: Refresh the web page
- **manifest.json changes**: Click refresh icon, then refresh web pages

---

## Testing WebSocket Connection

1. Start the backend server locally
2. Log in to the web app (creates session cookie)
3. Extension should auto-connect (check popup for status)
4. With DEBUG enabled, background.js logs connection state

### Dev Port Configuration

By default, the extension connects to `localhost:8000`. To change:
1. Click extension popup
2. Update the port number
3. Click reconnect

---

## Common Issues

### "Not logged in" status
- Ensure you're logged into the web app
- Check that session cookie exists for localhost

### Content script not injecting
- Verify the page URL matches manifest.json patterns
- Check for CSP errors in console
- Try refreshing the page

### WebSocket disconnects
- Check backend server is running
- Look for errors in service worker console
- Verify CORS/WebSocket settings in backend
