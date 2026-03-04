# Chrome Extension Refactoring Plan

## Overview

Refactor `extension/content.js` (2400+ lines) into modular components with centralized configuration.

## Goals

1. Organize content.js into clearly marked sections
2. Centralize timing constants
3. Review and document field types
4. Implement ATS-specific hints pattern
5. Fix YC/Work at a Startup bug

---

## Code Organization Approach

Due to Chrome MV3 content script limitations (no native ES module support), we'll use **organized sections within content.js** rather than separate files. This achieves the same clarity without requiring a build step.

### File Structure (Unchanged)

```
extension/
├── manifest.json          # No changes needed
├── background.js          # No changes needed
├── content.js             # Reorganized with clear sections (~2400 lines)
├── content-main.js        # No changes needed
└── popup/                 # No changes needed
```

### content.js Section Organization

```javascript
// ============================================================================
// SECTION 1: CONFIGURATION & CONSTANTS (~50 lines)
// ============================================================================
const DEBUG = false;
const TIMINGS = { ... };
const FIELD_TYPES = { ... };
const ATS_HINTS = { ... };
const ATS_DOMAINS = [ ... ];

// ============================================================================
// SECTION 2: UTILITIES (~200 lines)
// ============================================================================
// debugLog, isVisible, getSelector, isInputFunctional, findVisibleClickTarget
// hasActiveClass, dispatchMouseEvents, simulateInteraction, escapeHtml

// ============================================================================
// SECTION 3: FORM EXTRACTION (~800 lines)
// ============================================================================
// extractFormFields, extractFieldsFromContainer, extractButtonGroups
// Label matching, field type detection, combobox options

// ============================================================================
// SECTION 4: FORM FILLING (~600 lines)
// ============================================================================
// fillFormFields, fillInputByType, fillTextInput, fillSelect
// fillRadio, fillCheckbox, fillFileInput, fillCombobox, fillButtonGroup

// ============================================================================
// SECTION 5: FORM DISCOVERY & SUBMISSION (~300 lines)
// ============================================================================
// findApplicationForm, findApplyButton, detectAtsIframe
// submitForm, detectSubmitOutcome, waitForFormOrNavigation

// ============================================================================
// SECTION 6: PANEL UI (~500 lines)
// ============================================================================
// showMeltingPanel, hideMeltingPanel, renderMeltingPanel
// Mini button, styles, dragging

// ============================================================================
// SECTION 7: MESSAGE HANDLERS (~50 lines)
// ============================================================================
// chrome.runtime.onMessage listener
```

### Section Dependency Flow

```
SECTION 1: Constants/Config ─────────────────────────────────┐
                                                              │
SECTION 2: Utilities ◄────────────────────────────────────────┤
                                                              │
SECTION 3: Extraction ◄─── uses: Utils, Constants ◄──────────┤
                                                              │
SECTION 4: Filling ◄─── uses: Utils, Extraction, Constants ◄─┤
                                                              │
SECTION 5: Discovery ◄─── uses: Extraction, Constants ◄──────┤
                                                              │
SECTION 6: Panel ◄─── uses: Utils ◄───────────────────────────┤
                                                              │
SECTION 7: Message Handler ◄─── calls: all sections ◄────────┘
```

---

## Timing Constants Review

| Constant | Current | Location | Purpose | Recommendation |
|----------|---------|----------|---------|----------------|
| `CONDITIONAL_FIELD_DETECT_DELAY_MS` | 1500ms | L12 | Wait for JS-rendered conditional fields | Keep - empirically tuned |
| `COMBOBOX_OPEN_DELAY_MS` | 500ms | L15 | React Select dropdown open time | Keep - could be ATS hint |
| `FILL_START_DELAY_MS` | 400ms | L18 | React hydration before filling | Keep - prevents first-attempt failures |
| Combobox poll interval | 200ms | L2115 (inline) | Poll for API-backed options | Extract to constant |
| Combobox max attempts | 10 | L2116 (inline) | 2s timeout for options | Extract to constant |
| Button state wait | 100ms | L2053 (inline) | React state update | Extract to constant |
| Form/nav timeout | 5000ms | L1440 (inline) | Apply button click wait | Extract to constant |
| Submit outcome timeout | 5000ms | L2238 (inline) | Detect success/error | Extract to constant |
| Dropdown close delay | 300ms | L924 (inline) | Between combobox extractions | Extract to constant |

**Action**: Move all inline delays to `TIMINGS` object in constants section.

---

## Field Types Review

| Type | Extraction | Filling | Special Handling |
|------|------------|---------|------------------|
| **text** | Auto-detected | `fillTextInput()` | Includes email, tel, url, number, date, password |
| **textarea** | Auto-detected | `fillTextInput()` | Same as text |
| **select** | Auto-detected | `fillSelect()` | 5-strategy matching |
| **radio** | Auto-detected | `fillRadio()` | 6 strategies; ATS hint for label matching |
| **checkbox** | Auto-detected | `fillCheckbox()` | Simple toggle |
| **file** | Auto-detected | `fillFileInput()` | Base64 from background; DataTransfer API |
| **combobox** | role="combobox" | `fillCombobox()` | Opens dropdown, types, selects; polling |
| **button_group** | Button detection | `fillButtonGroup()` | Yes/No toggles; ATS hint for submit buttons |

**Observations**:
- Radio and button_group need ATS hints for edge cases
- Combobox has most complexity (extraction opens dropdowns, filling polls)
- File has unique flow (background fetches, content fills)

---

## ATS-Specific Behavior

### Approach: Hybrid (Feature Detection + ATS Hints)

**Rationale**:
- Feature detection handles unknown ATS platforms
- ATS hints optimize for known platforms
- Hints are additive, not replacement logic

### ATS Hints Schema

```javascript
{
  'ashbyhq.com': {
    // Radio buttons
    radioMatchByLabel: true,    // All radios have value="on"
    preferLabelClick: true,     // Click <label for="id"> first

    // Button groups
    buttonSubmitIsToggle: true, // type="submit" can be toggle option

    // Timing (optional override)
    comboboxDelayMs: 700,       // Slower API responses
  },
  'greenhouse.io': {
    knownIframeId: 'grnhse_iframe',
  },
  'workatastartup.com': {
    // YC uses messaging system, not traditional forms
    isMessagingSystem: true,    // Don't look for forms, just apply trigger
    skipHrefSelectors: true,    // Don't use a[href*="apply"] (matches /application nav)
    applyButtonIsDiv: true,     // Apply trigger is a div, not a/button
  },
}
```

### YC Bug Fix (Work at a Startup) ✅ IMPLEMENTED

**Problem**: Extension redirected to `apply.ycombinator.com/home` instead of job application.

**Root cause**:
1. `a[href*="/apply"]` matched nav dropdown and footer links on ycombinator.com
2. `/apply` URL fallback in Step 4 redirected to YC startup application
3. workatastartup.com uses messaging modal, needs placeholder context for field labeling

**Implemented Solution** (simpler than originally proposed):
```javascript
// 1. Skip Priority 1 selectors entirely on YC pages
const isYcPage = hostname.includes("workatastartup.com") || hostname.includes("ycombinator.com");
if (!isYcPage) {
  // href-based selectors only for non-YC sites
}

// 2. Filter nav/footer/dropdown in Priority 2 text detection
if (isYcPage && el.tagName === "A") {
  if (el.closest('footer, nav, [class*="dropdown"]')) continue;
  if (el.getAttribute("href") === "/apply") continue;
}

// 3. Skip /apply fallback on YC pages
if (!isYcPage && isJobPage) { /* /apply fallback */ }

// 4. Extract placeholder for textarea context (helps Claude understand messaging modal)
if (input.tagName === "TEXTAREA") {
  const placeholder = input.getAttribute("placeholder");
  if (placeholder) return `Message field: ${placeholder}`;
}
```

See `debug_extension/yc-analysis.md` for full details.

### Usage Pattern

```javascript
// At page load (content.js)
const hints = getHintsForHost(window.location.hostname);

// In fillRadio()
if (hints.radioMatchByLabel && fieldLabel) {
  // Try label matching first
}

// In fillRadio() click strategy
if (hints.preferLabelClick && target.radio.id) {
  // Try clicking label element
}

// In extractButtonGroups()
if (hints.buttonSubmitIsToggle) {
  // Allow type="submit" buttons as toggle options
}
```

---

## Implementation Order

### Phase 1: Constants & Configuration (~30 min)
1. Create `TIMINGS` object at top of content.js with all timing constants
2. Create `FIELD_TYPES` enum for field type strings
3. Create `ATS_HINTS` object with Ashby/Greenhouse/YC hints
4. Create `ATS_DOMAINS` array (move from detectAtsIframe)
5. Create `getHintsForHost()` helper function
6. Extract all inline delay values to `TIMINGS` object

### Phase 2: Reorganize into Sections (~1 hour)
1. Add section header comments (===== SECTION N: NAME =====)
2. Move functions into their logical sections (extraction, filling, panel, etc.)
3. Group related functions together within sections
4. Ensure no forward references (functions defined before use)
5. Update function JSDoc comments with section references

### Phase 3: Integrate ATS Hints (~45 min)
1. Add `const hints = getHintsForHost(location.hostname)` at top
2. Update `fillRadio()` to check `hints.radioMatchByLabel`
3. Update `fillRadio()` to check `hints.preferLabelClick`
4. Update `extractButtonGroups()` to check `hints.buttonSubmitIsToggle`
5. Update `detectAtsIframe()` to check `hints.knownIframeId`
6. **YC Fix**: Update `findApplyButton()` to check `hints.isMessagingSystem`:
   - Skip href-based selectors when `skipHrefSelectors: true`
   - Look for div/span with "Apply" text when `applyButtonIsDiv: true`
   - Skip elements inside nav/header

### Phase 4: Documentation & Testing (~45 min)
1. Add header comment documenting section structure
2. Test on Ashby job application (radio buttons, button groups)
3. Test on Greenhouse job application (iframe detection)
4. **Test on Work at a Startup** (YC): Verify Apply button is found, not /application nav
5. Test on unknown ATS (feature detection fallback)
6. Test panel visibility and dragging

---

## Critical Files

| File | Changes |
|------|---------|
| `extension/content.js` | Reorganize into sections; add constants, ATS hints at top |
| `extension/manifest.json` | No changes needed |
| `extension/background.js` | No changes needed |

---

## Verification

1. **Manual Testing** (reload extension after each code change):
   - Load extension in Chrome (`chrome://extensions` → Load unpacked)
   - **Ashby**: Test button groups (Yes/No), radio buttons with value="on"
   - **Greenhouse**: Test iframe detection, form extraction
   - **Work at a Startup (YC)**: Verify Apply button found, not /application nav link
   - Test panel visibility and dragging on various sites

2. **Console Verification**:
   - Enable `DEBUG = true` at top of content.js
   - Check for extraction/fill logging
   - Verify no JavaScript errors

3. **MCP Integration Test**:
   - Call `get_form_structure` via Claude on each ATS
   - Call `fill_form_fields` via Claude
   - Verify conditional field detection works
   - Verify YC correctly identifies as messaging system

4. **Regression Check**:
   - Verify existing fixes from session-fixes-2026-03-03.md still work:
     - Combobox polling for API-backed dropdowns
     - Button group detection via panel Fill button
     - Radio label matching for Ashby

---

## Risks & Technical Constraints

### Chrome MV3 Content Script Module Limitation

**Critical**: Chrome MV3 content scripts do NOT natively support ES modules (`import`/`export`). Background service workers do, but content scripts are injected without `type="module"`.

**Options**:

**Option A: Single File with IIFE Sections (Recommended)**
- Keep all code in content.js but organize into clearly marked sections
- Use `// ===== EXTRACTION ====` style section headers
- No build step required
- Extract constants to top of file
- Pros: Simple, no tooling, works immediately
- Cons: Still one large file (but well-organized)

**Option B: Build Tool (Rollup/esbuild)**
- Create separate module files
- Bundle into single content.js at build time
- Pros: Clean module separation, proper imports
- Cons: Requires build step, npm dependencies, more complex dev workflow

**Option C: Dynamic Script Injection Workaround**
- Main content.js injects `<script type="module" src="...">` tags
- Modules run in page context (MAIN world), not content script context
- Pros: Native ES modules
- Cons: Loses content script privileges, security concerns, communication overhead

**Recommendation**: Option A for now (organized single file), with clear section markers. This provides organizational clarity without build complexity. Can migrate to Option B later if needed.

---

## Future Improvements

### 1. Make `hasActiveClass()` More Specific

**Current**: Checks if any class name *contains* "active" or "selected" as a substring.

**Risk**: Could false-positive on classes like `"interactive"` or `"preselected-option"`.

**Improvement**: Match the keyword as a segment after splitting on common CSS module delimiters (`_`, `-`).

```javascript
function hasActiveClass(element) {
  for (const className of element.classList) {
    // Split on _ or - (CSS module delimiters), then check for exact keyword match
    const segments = className.toLowerCase().split(/[_-]/);
    if (segments.includes("active") || segments.includes("selected")) {
      return true;
    }
  }
  return false;
}
```

### 2. Per-Domain Panel Position

**Current**: Panel position is saved globally via `chrome.storage.local.set({ meltingPanelPosition })`.

**Issue**: Users may prefer different positions on different sites (e.g., bottom-left on Greenhouse, bottom-right on Ashby).

**Improvement**: Key position by domain:

```javascript
// Save
const domain = window.location.hostname;
chrome.storage.local.set({ [`panelPosition:${domain}`]: panelPosition });

// Load
chrome.storage.local.get([`panelPosition:${domain}`], (result) => {
  panelPosition = result[`panelPosition:${domain}`] || null;
});
```
