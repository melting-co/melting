# V2 Deferred Features

Features intentionally deferred from V2 initial launch. Can be added post-launch.

---

## Sourcing Manager (Company Discovery)

**V1 Location:** `src/melting/core/sourcing/sourcing_manager.py`

**What it does:**
- Receives discovered companies from startups.gallery scraper via webhook
- For each company: create/find → Apollo enrich → queue job discovery
- Waits for job scrapes to complete
- Creates "daily intelligence report" with stats

**Dependencies:**
- `intelligence_dao` - Stores daily reports
- `scraping_dao` - Tracks scraper state (for local scraper workaround)

**Why deferred:**
- Automated discovery feature, not core CRUD
- V2 works without it - users can manually add companies
- Only 2 call sites (webhook + reports endpoint)

**If added later:**
```python
# tasks/company_sourcing.py
async def process_discovered_companies(companies: List[Dict]) -> Dict:
    """Process discovered companies - called by webhook."""
    for company_data in companies:
        company = await company_manager.create(company_data["domain"])
        await company_manager.find_jobs(company_id=company["id"])
```

**Tables needed:**
- `daily_intelligence_reports` (optional - could skip daily reports entirely)

---

## Inbox Monitoring (Gmail Response Detection)

**V1 Location:** `src/melting/core/outreach/inbox_monitoring.py`

**What it does:**
- Scheduled task (every 3 hours via APScheduler)
- Scans Gmail inbox for responses from contacts in active sequences
- Updates contact enrollment status to "responded"

**Why deferred:**
- Background automation, not core functionality
- Email sending/drafting works without response detection
- Can be added as enhancement after launch

**If added later:**
- Add to `tasks/` directory
- Schedule via APScheduler in `tasks/scheduler.py`

---

## Notifications

**V1 Location:** `src/melting/core/dao/notifications_dao.py`

**What it does:**
- User notifications (response detected, application approved, etc.)
- Used by sequence_manager and onboarding_manager

**Why deferred:**
- Nice-to-have feature, not core functionality
- App works without in-app notifications

**If added later:**
- Add `notifications` table to schema
- Add `notifications_dao.py` to V2
- Integrate with relevant managers

---

## Template Favorites/System Templates

**V1 had:**
- System templates (shared across all users)
- User can hide system templates
- User can favorite templates

**V2 simplified to:**
- All templates are user-owned
- Usage-based sorting (most used first)
- No favorites/hidden complexity

**Why removed:**
- Simplifies template management
- Usage sorting achieves similar goal as favorites
- System templates added complexity without much value

---

## SECURITY: Sequences IDOR Vulnerability (CRITICAL)

**Location:** `src/melting_v2/api/routes/sequences.py`

**Issue:** 4 endpoints don't validate user ownership - any authenticated user can access any sequence by ID:

| Endpoint | Risk |
|----------|------|
| `GET /{sequence_id}` | View any user's outreach sequence |
| `PATCH /{sequence_id}` | Modify any user's sequence |
| `DELETE /{sequence_id}` | Delete any user's sequence |
| `GET /{sequence_id}/enrollments` | View who any user is targeting |

**Root cause:** DAO queries filter only by `sequence_id`, not `user_id`:
```sql
SELECT * FROM sequences WHERE id = $1  -- Missing: AND user_id = $2
```

The manager even has a comment: `"user_id: User UUID (for authorization, not currently enforced)"`

**Attack scenario:**
1. Attacker signs up for legitimate account
2. Obtains victim's sequence UUID (network inspection, enumeration)
3. Calls API directly to view/modify/delete victim's sequences

**Risk level:** Low with single user, **CRITICAL** in multi-user production

**Fix required:**
1. Update DAO methods to validate `user_id` in WHERE clauses
2. Update manager methods to require and pass `user_id`
3. Update routes to pass `current_user.user_id` to all sequence operations

**Files to modify:**
- `src/melting_v2/core/dao/contact_tracking_dao.py` (sequence queries)
- `src/melting_v2/core/sequence_manager.py`
- `src/melting_v2/api/routes/sequences.py`

---

## UI: Dead Buttons & Un-wired Features

**Audit date:** 2025-01-15

### Dead Buttons (No Handler)

| File | Line | Element | Issue |
|------|------|---------|-------|
| `MessageComposer.tsx` | 413-421 | "Regenerate" button | Empty onClick with `// TODO: Regenerate draft` |
| `SignalsSection.tsx` | 127-130 | "View company" button | No onClick handler (not visible - signals not implemented) |
| `SignalsSection.tsx` | 132-135 | "Track company" button | No onClick handler (not visible - signals not implemented) |
| `SignalsSection.tsx` | 221-224 | "View all" button | No onClick handler (not visible - signals not implemented) |

### Stub Handlers (Do Nothing Useful)

| File | Line | Function | Issue |
|------|------|----------|-------|
| `MessageComposer.tsx` | 123-126 | `handleSaveDraft()` | Just closes modal, doesn't save draft to backend |
| `PipelinePage.tsx` | 325-336 | `onEnrich` callback | console.log + fake 2s delay. Should use `useEnrichJob` hook (already exists, works on Company Page) |

### Un-wired Features (Backend Exists, Frontend Stub)

#### Job Enrichment on Pipeline Page
- **Location:** `frontend/src/pages/PipelinePage.tsx:325-336`
- **Problem:** "Enrich Details" button in JobDetailPanel uses a stub handler
- **Working implementation:** `frontend/src/components/company/JobsTab.tsx:60-71` uses `useEnrichJob` hook correctly
- **Fix:** Import and use `useEnrichJob` hook with callback to update selected job state

```tsx
// Current (broken):
onEnrich={async () => {
  console.log('Enriching job:', selectedJob.id);
  await new Promise(resolve => setTimeout(resolve, 2000));
}}

// Should be:
const { enrichJob, isEnriching } = useEnrichJob((enrichedJob) => {
  setSelectedJob(enrichedJob);
  refetchJobs(); // or however pipeline refreshes its data
});
// ...
onEnrich={() => enrichJob(selectedJob.id)}
isEnriching={isEnrichingJob}
```

### Unimplemented Features (Frontend + Backend Missing)

#### Signals Section
- **Location:** `frontend/src/pages/DashboardPage.tsx:32-33`
- **What it is:** Funding/hiring news feed for tracked companies
- **Current state:** Passes empty array `signals={[]}`, shows "No recent signals" empty state
- **Comment:** `// Signals are not yet implemented in v2 backend - show empty state`
- **Backend needed:** Endpoint to aggregate company news/signals
- **Frontend needed:** Wire up data fetching, implement button handlers in `SignalsSection.tsx`

#### Draft Regeneration
- **Location:** `frontend/src/components/messaging/MessageComposer.tsx:413-421`
- **What it is:** AI regenerate button for email drafts in sequence review
- **Current state:** Button visible with `<Sparkles>` icon but onClick is empty TODO
- **Backend needed:** Endpoint to regenerate draft with LLM (may already exist)
- **Frontend needed:** Wire up to API, handle loading state

#### Save Draft
- **Location:** `frontend/src/components/messaging/MessageComposer.tsx:123-126`
- **What it is:** Save email draft without sending
- **Current state:** `handleSaveDraft()` just closes modal
- **Decision needed:** Is this feature wanted? If not, remove the button. If yes, implement.

---

## Frontend Testing: Onboarding Flow

**Related plan:** `src/melting_v2/plans/ux_improvements_jan14/onboarding_flow.md`

### SetPasswordPage Tests
**File:** `frontend/src/pages/__tests__/SetPasswordPage.test.tsx`

- Disables submit button when password requirements not met
- Shows validation errors for mismatched passwords
- Shows all password requirement indicators
- Enables submit when all requirements met
- Calls onComplete after successful password change
- Displays API error messages on failure

### ProfileWizard Tests
**File:** `frontend/src/components/onboarding/__tests__/ProfileWizard.test.tsx`

- Shows welcome message when all fields missing (first login)
- Shows missing fields checklist when some fields missing
- Renders correct missing field labels
- Calls onNavigateToSettings when CTA clicked
- Cannot be dismissed via backdrop click
- Cannot be dismissed via escape key

### App Loading State Tests
**File:** `frontend/src/app/__tests__/App.test.tsx`

- Shows spinner while auth is loading
- Shows spinner while profile status is loading (after auth)
- Shows SetPasswordPage when mustChangePassword is true
- Blocks all routes when mustChangePassword is true
- Shows wizard over dashboard when profileComplete is false
- Shows dashboard without wizard when profileComplete is true
- Shows dashboard on profile fetch error (graceful degradation)

---
