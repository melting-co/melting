# Frontend V2 Design Review Prompt

Use this prompt with Claude + Playwright MCP to review and improve the Melting frontend.

---

## Setup

First, start the dev server:
```bash
cd frontend_v2 && npm run dev
```

The app runs at http://localhost:5174

---

## Review Prompt

```
I need you to review the Melting V2 frontend using Playwright MCP. This is a job search automation platform with a Notion-inspired dark theme.

## Pages to Review

Navigate to each page and take screenshots:

1. **Login** - http://localhost:5174/login
2. **Onboarding** - http://localhost:5174/onboarding (click through all 6 steps)
3. **Dashboard** - http://localhost:5174/
4. **Company Page** - http://localhost:5174/companies/comp-1 (check all 5 tabs)
5. **Pipeline** - http://localhost:5174/pipeline
6. **Settings** - http://localhost:5174/settings (check all 4 tabs)

Also test:
- Click the notifications bell icon
- Open the command palette (Cmd+K)
- Open the user menu dropdown
- Resize browser to mobile width (375px) and check responsive behavior

## What to Look For

1. **Visual Polish**
   - Spacing consistency (padding, margins, gaps)
   - Typography hierarchy (headings, body, captions)
   - Color usage (accent color, text contrast, borders)
   - Hover/focus states
   - Transitions and animations

2. **Component Issues**
   - Misaligned elements
   - Truncation problems
   - Missing hover states
   - Inconsistent button styles
   - Form field styling

3. **Missing Features**
   - Tooltips for icon buttons
   - Keyboard navigation
   - Focus rings/accessibility
   - Micro-interactions
   - Toast notifications in action

4. **Mobile Issues**
   - Touch targets too small
   - Content overflow
   - Navigation usability

## Improvements to Consider

After reviewing, suggest and implement improvements from this list:

### High Priority
- [ ] Add tooltips to icon buttons (bell, search, menu)
- [ ] Add subtle hover animations to cards
- [ ] Improve focus states for accessibility
- [ ] Add transition animations for dropdowns/modals
- [ ] Fix any visual bugs found

### Nice to Have
- [ ] Add skeleton loading to company page tabs
- [ ] Add toast notification demos
- [ ] Add keyboard shortcuts hint in footer
- [ ] Add "shake" animation for errors
- [ ] Add progress indicator for multi-step forms
- [ ] Add avatar/initials component for contacts
- [ ] Add confirmation dialogs for destructive actions
- [ ] Add drag-and-drop visual feedback for pipeline

### Design Refinements
- [ ] Review and adjust spacing scale
- [ ] Ensure consistent border radius
- [ ] Add subtle shadows to elevated elements
- [ ] Improve empty state illustrations
- [ ] Add subtle gradients or depth to header

## Output Format

After reviewing each page:
1. List specific issues found with screenshots
2. Propose fixes with code snippets
3. Implement the high-priority improvements
4. Update the PROGRESS_LOG.md with changes

Focus on polish that makes the app feel professional and delightful to use.
```

---

## Quick Commands

```bash
# Start dev server
cd frontend_v2 && npm run dev

# Build for production
cd frontend_v2 && npm run build

# Type check
cd frontend_v2 && npm run typecheck
```
