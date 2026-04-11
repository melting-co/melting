# Extension Form Extraction — How It Works

This documents how the extension content scripts find and extract job application form fields from any web page. Source lives in `extension/src/content/form/` — `extractor.js` (discovery + extraction) and `filler.js` (filling + submission).

## Overview

The extension uses content scripts injected into job application pages. When the backend sends an `extract_form` command via WebSocket → background script → content script message, it triggers a multi-step pipeline:

```
findApplicationForm()  →  Page-level discovery (iframes, Apply buttons, /apply fallback)
    ↓
extractFormFields()    →  Find all <input>, <select>, <textarea> on the page
    ↓
matchInputsToLabels()  →  Top-down semantic label matching via visual proximity
    ↓
Return structured data  →  {selector, type, label, value, options, context}
```

## Step 1: Page-Level Discovery (`findApplicationForm`)

Before extracting fields, the script must get to the actual application form. Job listings often don't show the form directly. The discovery pipeline runs in order:

### 1a. ATS Iframe Detection (`detectAtsIframe`)

Many companies embed ATS forms (Greenhouse, Lever, Ashby, etc.) in cross-origin iframes on their own domain. Content scripts can't reach into cross-origin iframes, so we detect them and navigate directly to the iframe `src`.

**How it works:**
- Checks for well-known iframe IDs first (`#grnhse_iframe` for Greenhouse)
- Then iterates all `<iframe[src]>` elements on the page
- Parses each iframe `src` as a URL and checks if the **hostname** matches a known ATS domain
- Uses hostname matching (not substring) to avoid false positives (e.g., a Google API iframe with `greenhouse.io` in a query parameter)
- Skips same-origin iframes and iframes for the current ATS domain (prevents redirect loops)

**Supported ATS domains:** Greenhouse, Lever, Ashby, Dover, YC/Work at a Startup, Workday, iCIMS, SmartRecruiters, Jobvite, BambooHR, JazzHR

If an ATS iframe is found, returns `{apply_button_url: iframeSrc}` — background.js handles the navigation.

### 1b. Apply Button Detection (`findApplyButton`)

If no iframe is found, looks for an Apply button that might navigate to the form.

**Detection priority:**
1. **CSS selectors** — `a[href*="/apply"]`, `.apply-button`, `[class*="apply-btn"]`, etc.
2. **Text patterns** — Buttons/links with text matching "Apply", "Apply Now", "Start Application", etc.

If the Apply button has an `href` that would navigate the page (different origin OR different pathname), the URL is returned for background.js to handle navigation. Hash-only links (`#apply`) and `javascript:` URIs are safe to click in-page.

### 1c. Direct Form Check

If no iframe and no navigating Apply button, checks if form fields already exist on the current page via `extractFormFields()`.

### 1d. `/apply` URL Convention Fallback

If nothing is found at all and the current URL looks like a job page (path contains `/jobs/`, `/careers/`, `/positions/`, `/openings/`, `/role/`, or `/job/`), tries appending `/apply` to the current URL path. Some sites (e.g., Stripe) use this convention with no visible link from the listing page. This fallback is scoped to job-like URLs to avoid false positives on unrelated pages.

### 1e. Click Apply Button

If an Apply button was found but doesn't navigate (e.g., it opens a modal), clicks it and waits up to 5 seconds for either a URL change or new form fields to appear in the DOM via `MutationObserver`.

### Multi-Hop Navigation (background.js)

Background.js wraps the content script response in a redirect loop (`MAX_REDIRECTS = 3`). Each time content.js returns `apply_button_url`, background.js navigates the tab and re-runs extraction. This handles chains like:

```
Stripe listing page → /apply page → Greenhouse iframe → Greenhouse form
    (hop 1)              (hop 2)          (hop 3: fields extracted)
```

## Step 2: Field Extraction (`extractFormFields`)

Once on the form page, extracts every interactive form element.

### Container Discovery

1. Find all `<form>` elements on the page
2. Extract fields from each form
3. Also extract from `document.body` to catch inputs outside `<form>` tags (common in modern SPAs)
4. Deduplicate by CSS selector

### Input Filtering

For each `<input>`, `<select>`, and `<textarea>`:
- **Skip:** `type="hidden"`, `type="submit"`, `type="button"`
- **Skip:** Elements that aren't "functional" — not visible AND no visible parent wrapper
- **Group:** Radio buttons and checkboxes with the same `name` attribute are grouped (only one entry per group)

### Functional Input Check (`isInputFunctional`)

Some modern UIs hide the actual `<input>` and show a styled wrapper. The script handles this by:
- If the input itself is visible → functional
- For checkbox, radio, and file inputs: walk up to 5 parent levels looking for a visible container
- This catches styled toggle buttons, custom file upload dropzones, etc.

## Step 3: Label Matching (`matchInputsToLabels`)

This is the core algorithm. Modern ATS forms often have labels far from inputs in the DOM, use styled components, or have multiple identical input structures only distinguishable by visual position. The script uses **top-down semantic label matching** based on visual proximity.

### Finding Label Candidates (`findLabelCandidates`)

Scans the container for text elements that look like field labels:

**Element types:** `<label>`, `<span>`, `<div>`, `<p>`, `<legend>`, `<h1>`-`<h6>`, `<dt>`, `<th>`

**Filters:**
- Must be visible (non-zero dimensions, not `display:none`/`visibility:hidden`/`opacity:0`)
- Not inside an input, select, textarea, or button
- Text length 1-100 characters
- Not pure punctuation/symbols (lone asterisks, bullets)
- Not button/action text ("Upload", "Browse", "Choose file", etc.)

Each candidate captures: element reference, text content, bounding rect, whether it has `*` or `:` marker, whether it's a `<label>` element.

### Explicit Label Check (`getExplicitLabel`)

Before proximity matching, checks for explicit label associations (these are definitive):

1. `<label for="inputId">` matching the input's ID
2. Parent `<label>` element wrapping the input
3. `aria-label` attribute
4. `aria-labelledby` attribute referencing another element

Skips labels that look like button text (e.g., Greenhouse uses `<label for="resume">Attach</label>`).

### Proximity Scoring (`calculateProximityScore`)

For each (input, label) pair, calculates a score based on:

| Factor | Points | Description |
|--------|--------|-------------|
| Visual proximity | 0-100 | Closer = higher. 0px = 100pts, 500px = 0pts |
| Label above input | +25 | Most common layout pattern |
| Label left of input, same row | +20 | Horizontal form layouts |
| `<label for="id">` match | +200 | Definitive explicit association |
| `<label>` element | +5 | Small bonus |
| Required marker (`*` or `:`) | +5 | Looks like a label |
| Same form container | +20 | Same `<fieldset>`, `<section>`, `.form-group`, etc. |
| Same vertical column | +10 | Grid layout alignment |
| Label below input | -40 | Unusual, penalize |
| Label far right of input | -30 | Unusual, penalize |
| Distance > 300px | -20 | Too far away |

### Greedy Assignment

1. Score all (input, label) pairs
2. Sort by score descending
3. Greedily assign: best-scoring pair first, then next best, skipping already-assigned inputs/labels
4. Only accept matches with positive scores

This ensures each input gets at most one label, and each label is used at most once.

## Step 4: Building the Field Object

Each extracted field becomes:

```json
{
  "selector": "#first_name",          // CSS selector to target this element
  "type": "text",                      // Normalized type
  "id": "first_name",                 // Element ID (if any)
  "value": null,                       // Current value (for pre-filled fields)
  "label": "First Name *",            // Matched label text
  "context": null,                     // Extra context (radio/checkbox questions, file sections)
  "options": [...]                     // For select/radio/checkbox: available options
}
```

### Field Types

Normalized to: `text`, `email`, `tel`, `url`, `number`, `date`, `file`, `password`, `textarea`, `select`, `radio`, `checkbox`, `button_group`, `combobox`

### Selector Generation (`getSelector`)

Generates a unique CSS selector for each element:
1. If element has `id` → `#elementId`
2. If element has `name` → `[name="elementName"]`
3. Otherwise → Build a path with `nth-of-type` and class names up to the nearest ancestor with an ID

### Context for Radio/Checkbox Groups

Radio and checkbox groups get extra `context` — the question text. Found using visual proximity: looks for text elements **above** or **to the left** of the entire radio group's bounding box. Scores higher for question-like content (contains `?`, starts with "Are", "Do", "Is", etc.).

### Select/Radio/Checkbox Options

- **Select:** All `<option>` elements with value and display text
- **Radio/Checkbox:** All sibling inputs with the same `name`, returning `[{value, text}]` dicts (text is the associated label)
- **Button Group:** All `<button>` children of the group container, returning `[{value, text}]` dicts

### Button Group Extraction (`extractButtonGroups`)

Modern ATS forms (Ashby, etc.) use plain `<button>` elements for Yes/No questions instead of `<input type="radio">`. These are invisible to standard input queries.

**Detection:** Groups all `<button>` elements by their parent element. A parent with 2-6 visible, non-submit buttons with short text (<=40 chars) is considered a toggle group.

**Filtering:** Skips `type="submit"` buttons, buttons with submit-like text ("Apply", "Submit"), and buttons inside `<nav>`, `[role="navigation"]`, `[role="toolbar"]`, `[role="menubar"]`.

**Label:** Uses `findNearestLabelText()` which walks up the DOM looking for text elements that aren't inside the button group itself.

**Selected state:** Checks `aria-pressed="true"`, `.selected`, `.active`, or `data-state="on"`.

### Combobox Extraction (`extractNonInputComboboxes`)

Some ATS forms use `<div role="combobox">` instead of `<select>` for searchable dropdowns (location pickers, etc.). `<input role="combobox">` elements are handled by the main extraction loop via `getFieldType()`, but non-input comboboxes need separate detection.

**Detection:** Queries `[role="combobox"]` and filters out `<input>`, `<select>`, `<textarea>` (already handled). Gets label via explicit associations or `findNearestLabelText()`.

**Options:** Not extracted statically (they load dynamically when the user types). Set to `null`.

## Form Filling (`fillFormFields`)

After extraction, Claude decides what values to fill. The fill pipeline:

| Type | Method |
|------|--------|
| Text/email/tel/etc. | Sets value via native property setter (bypasses React), dispatches `input` + `change` events inside `simulateInteraction()` (focus/blur lifecycle) |
| Select | Progressive matching: exact value → case-insensitive value → exact text → case-insensitive text → partial text. Uses `simulateInteraction()` |
| Radio | Progressive matching: exact value → case-insensitive value → exact label → case-insensitive label → partial label/value. Clicks visible wrapper via `findVisibleClickTarget()` for styled toggles |
| Checkbox | Interprets `true`/`"true"`/`"yes"`/`"1"` as checked. Clicks visible wrapper, verifies state |
| Button Group | Finds button by text (exact → case-insensitive → partial), clicks it. Verifies via `aria-pressed`, `.selected`, `.active`, `data-state` |
| Combobox | Finds inner `<input>`, types value via native setter, waits 600ms for dropdown, selects best match from `[role="option"]` elements via ARIA listbox |
| File | Decodes base64 data → Blob → File → DataTransfer API to set `input.files` |

The native property setter trick (`Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set`) is critical for React-controlled components where setting `.value` directly doesn't trigger React's synthetic event system.

### Conditional Field Detection

After filling all fields, `fillFormFields()` detects new fields that appeared as a result of the fill (e.g., selecting "Other" reveals a text input, selecting "Yes" for sponsorship reveals a visa type dropdown).

**How it works:**
1. **Before filling** — snapshots all current field selectors via `extractFormFields()`
2. **Fills all fields** — normal fill pipeline
3. **Waits 800ms** — gives JS event handlers time to show/hide conditional fields
4. **Re-extracts** — runs `extractFormFields()` again
5. **Diffs** — any field with a selector not in the original snapshot is a `new_field`

If `new_fields` is present in the response, Claude calls `fill_form_fields` again with values for those fields. This can repeat for multiple levels of conditional fields (e.g., selecting a country reveals a state dropdown, selecting a state reveals a city field).

The MCP `fill_form_fields` response includes `new_fields` with the same structure as `get_form_structure` fields.

## Submit Detection (`submitForm` / `detectSubmitOutcome`)

After filling, submission is detected by:

1. **URL change** → Navigation to confirmation page (checked every 100ms)
2. **Success DOM elements** → Elements with classes like `success`, `thank`, `confirmation` containing keywords like "submitted", "received"
3. **Error DOM elements** → Elements with classes like `error`, `invalid`, `[role="alert"]`
4. **Timeout heuristics (5s):**
   - Form disappeared or input count dropped by >50%
   - Submit button became disabled or hidden
   - Page text contains "thank you for applying", "application submitted", etc.
