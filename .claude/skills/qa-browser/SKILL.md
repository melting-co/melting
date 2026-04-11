---
name: qa-browser
description: Use when verifying UI behavior in a browser — smoke tests, interaction testing, visual regression, and accessibility checks. Uses Playwright MCP for browser automation.
---

# Browser QA

STARTER_CHARACTER = 🌐

When starting, announce: "🌐 Using QA-BROWSER skill — Testing in the browser"

## Pre-check

1. Verify Playwright MCP is available (check for `mcp__playwright__` tools)
2. If no browser MCP is configured: **STOP** and tell the user to set one up first
3. Confirm dev servers are running (`./scripts/run_dev_server.sh`). Ports auto-detect — check the script output or `logs/server.log` for actual ports (defaults: backend 8000, frontend 5174).
4. If targeting a different URL (staging, prod), confirm with the user

## Authentication

Most Melting pages are protected — unauthenticated users get redirected to `/login`.

### Login Flow

1. Navigate to the frontend URL (default `http://localhost:5174/login`)
2. Fill email and password fields
3. Click "Continue"
4. Wait for redirect to the app

**Ask the user for credentials** before starting if you don't have them. There is no dev-mode auth bypass.

If already logged in (session cookie present), skip the login step.

### Verifying Auth State

After login, confirm:
- No redirect back to `/login`
- Page content loads (not just the login form)
- Check for `session_id` cookie in browser state

## Testing Phases

Run these phases in order. Skip phases that aren't relevant to the change.

### Phase 1: Smoke Test

Quick health check — does the app load and work at all?

- [ ] Page loads without console errors
- [ ] No failed network requests (check for 4xx/5xx)
- [ ] No JavaScript exceptions in console

### Phase 2: Interaction Testing

Test the actual user flows affected by the change:

- [ ] Navigation works (links, buttons, routing)
- [ ] Forms submit with valid data
- [ ] Forms show validation errors with invalid data
- [ ] Critical user journeys complete end-to-end

For each interaction:
1. Describe the action taken
2. Describe the expected result
3. Describe the actual result
4. Screenshot if there's a discrepancy

### Phase 3: Visual Regression

Check layout and appearance at key breakpoints:

| Breakpoint | Width | Check |
|-----------|-------|-------|
| Mobile | 375px | Layout doesn't break, text readable |
| Tablet | 768px | Layout adapts correctly |
| Desktop | 1440px | Full layout as designed |

Look for:
- Layout shifts or overlapping elements
- Text truncation or overflow
- Missing images or icons
- Incorrect spacing or alignment

### Phase 4: Accessibility

- [ ] Keyboard navigation works (Tab through all interactive elements)
- [ ] Focus indicators visible
- [ ] Screen reader landmarks present (`<main>`, `<nav>`, `<header>`)
- [ ] All images have alt text
- [ ] Form inputs have associated labels

## Context Window Protection

**Do not paste full page HTML or long console output into the conversation.**

Save findings to a file:

```markdown
# Browser QA Report — YYYY-MM-DD

## Target: {URL}
## Change: {what was changed}

## Smoke Test: PASS / FAIL
{details only if failed}

## Interactions: PASS / FAIL
{list of tested flows and results}

## Visual: PASS / FAIL
{layout issues found, if any}

## Accessibility: PASS / FAIL
{violations found, if any}

## Recommendation: Ship / Ship with Fixes / Block
```

Write this to `${SPEC_DIR}/qa_debug_sessions/NNN_browser-qa-description.md` (sequential numbering based on existing files).

## Process

### Step 1: Set Up
- Verify Playwright MCP is available
- Confirm target URL is accessible
- Log in if needed (ask user for credentials)
- Identify which flows to test (based on the code change)

### Step 2: Run Phases
- Phase 1 always (smoke test is fast)
- Phase 2 for any functional change
- Phase 3 for any visual/layout change
- Phase 4 for any new interactive elements

### Step 3: Log Session

Write the full browser QA report to `${SPEC_DIR}/qa_debug_sessions/NNN_browser-qa-description.md`. This preserves what was tested, what passed/failed, and any screenshots taken.

### Step 4: Report
- Summarize verdict in conversation: Ship / Ship with Fixes / Block
- List blockers if any
- Announce: "🌐 Browser QA logged to qa_debug_sessions/"
