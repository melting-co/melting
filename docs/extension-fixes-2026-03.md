# Chrome Extension Fixes - March 2026

This document consolidates all fixes made to the Chrome extension in the `extension-bugs` branch.

## Summary

Fixed multiple issues with form auto-fill functionality across various ATS platforms (Greenhouse, Ashby, Lever, YC/Work at a Startup).

### Key Improvements

1. **Multi-select checkbox groups** - Support for country/region selection fields
2. **Radio button label matching** - Handles Ashby forms where all radios have `value="on"`
3. **Combobox option extraction** - Opens React Select dropdowns to extract options
4. **YC/Work at a Startup** - Proper Apply button detection on YC pages
5. **UI redesign** - Dark theme, draggable panel, mini button, new branding

---

## Form Filling Fixes

### 1. Dropdown/Combobox Fields

**Problem**: React Select dropdowns had text typed but options weren't selected.

**Root Cause**: `input.focus()` doesn't trigger React Select dropdowns. React requires `MouseEvent` with coordinates.

**Fix**:
- Added `dispatchMouseEvents()` helper with proper `clientX`/`clientY`
- Added `extractComboboxOptions()` to open dropdowns and extract options
- Made extraction functions async to handle dropdown delays
- Added polling loop (200ms × 10 attempts = 2s) for API-backed dropdowns

### 2. Radio Button Matching (Ashby)

**Problem**: Ashby forms have all radio buttons with `value="on"`, so value-based matching selects the first radio.

**Fix**: Added label-first matching strategy in `fillRadio()`:
1. Match by `fieldLabel` from Claude's request (highest priority)
2. Only match by `value` if values are unique across options
3. Click `<label for="id">` element (most reliable for Ashby)

### 3. Multi-Select Checkbox Groups (Greenhouse)

**Problem**: Checkbox groups like "Select countries you can work in" weren't being filled.

**Fix**:
- `fillCheckbox()` now detects array values and delegates to `fillCheckboxGroup()`
- `fillCheckboxGroup()` matches by label text (not numeric value IDs)
- Uses `CSS.escape()` for IDs with special characters

**Usage**:
```json
{"selector": "#countries", "value": ["US", "UK", "Canada"], "label": "Work countries"}
```

### 4. Selector Escaping for Special Characters

**Problem**: Greenhouse IDs contain `[]` (e.g., `question_49865579[]_283743700`) which breaks `querySelector()` after JSON serialization strips escape backslashes.

**Fix**: Fall back to `getElementById()` when `querySelector()` throws.

### 5. Button Group Detection

**Problem**: Yes/No button groups worked via MCP but not via panel "Fill" button.

**Fix**: Updated `getFieldType()` to detect button group containers (DIV/SPAN with 2+ buttons).

---

## YC / Work at a Startup Fixes

**Problem**: Extension redirected to `apply.ycombinator.com/home` (YC startup application) instead of job applications.

**Root Causes**:
1. `a[href*="/apply"]` matched nav/footer links
2. `/apply` URL fallback redirected to YC startup application
3. "Apply to role ›" button pattern wasn't matched

**Fixes**:
1. Skip href-based selectors on YC pages
2. Filter nav/footer/dropdown elements in text-based detection
3. Skip `/apply` URL fallback on YC pages
4. Added `/^apply\s+to\s+role/i` pattern
5. Extract placeholder text for textarea context

---

## UI Improvements

### Panel Redesign

- **Draggable**: Header is drag handle, position saved to storage
- **Mini button**: Floating logo appears when panel closed, click to reopen
- **Styling**: Ice-blue color scheme (#5bc0eb), gradients, better shadows
- **Logo**: Inline SVG M icon in header

### Popup Redesign

- **Dark theme**: Matches panel styling
- **Simplified**: Removed redundant auto-fill section (handled by panel)
- **Logo**: Full Melting SVG in header

### Frame Handling

- Panel only shows in top frame (`window === window.top`)
- Content scripts run in all frames (`all_frames: true`)
- Messages target main frame only (`frameId: 0`)

---

## Timing Constants

| Constant | Value | Purpose |
|----------|-------|---------|
| `CONDITIONAL_FIELD_DETECT_DELAY_MS` | 1500ms | Wait for conditional fields after filling |
| `COMBOBOX_OPEN_DELAY_MS` | 500ms | React Select dropdown open time |
| `FILL_START_DELAY_MS` | 400ms | Let React hydrate before filling |
| Combobox poll interval | 200ms | Poll for API-backed options |
| Combobox max attempts | 10 | 2s timeout for options |

---

## Files Modified

### Extension

| File | Changes |
|------|---------|
| `extension/content.js` | Async extraction, combobox options, radio/checkbox fixes, panel UI |
| `extension/background.js` | Frame targeting (`frameId: 0`) |
| `extension/manifest.json` | `all_frames: true` for content scripts |
| `extension/popup/popup.html` | Dark theme, logo, removed auto-fill section |
| `extension/popup/popup.css` | Complete dark theme rewrite |
| `extension/popup/popup.js` | Removed auto-fill code |

### MCP Server

| File | Changes |
|------|---------|
| `src/melting/mcp_server/tools/application_tools.py` | `FormFieldValue.value: str \| list[str]`, updated docstrings |
| `src/melting/mcp_server/skills/melting-apply/references/form-filling-guide.md` | Radio, checkbox, combobox guidance |
| `src/melting/mcp_server/prompts/review_applications.md` | Updated combobox instructions |

---

## Testing Performed

- **Greenhouse**: Checkbox groups, iframe detection
- **Ashby**: Radio buttons with `value="on"`, button groups, combobox polling
- **YC**: Apply button detection, messaging modal extraction
- **Panel**: Visibility, dragging, mini button, position persistence

---

## Known Issues (Non-blocking)

```
content.js diagnostics:
  - Line 578: 'inputRect' declared but never read
  - Line 2162: 'await' has no effect on type
  - Line 2377: 'sender' declared but never read
  - Line 2474: 'await' has no effect on type
```

These are minor linting issues that don't affect functionality.

---

## Future Improvements

See `docs/extension-refactoring-plan.md` for planned refactoring work.
