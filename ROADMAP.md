# Melting Roadmap: Unimplemented Features & Technical Debt

Generated: 2026-01-15

This document catalogs unimplemented endpoints, stub methods, and planned features that need completion.

---

## Priority Legend
- **P0 - Critical**: Security issues, data loss risks
- **P1 - High**: Core functionality gaps affecting user workflows
- **P2 - Medium**: Nice-to-have features, UX improvements
- **P3 - Low**: Deferred features, future enhancements

---

## P0 - Critical Security Issues

### ~~Sequences IDOR Vulnerability~~ ✅ RESOLVED
**Location:** `src/melting/api/routes/sequences.py`

**Issue:** 4 endpoints didn't validate user ownership - any authenticated user could access any sequence by ID.

**Resolution (2025-01-15):**
1. ✅ Updated DAO methods to require `user_id` and add to WHERE clauses
2. ✅ Updated manager methods to require and pass `user_id`
3. ✅ Updated routes to pass `current_user.user_id` to all sequence operations
4. ✅ Added IDOR protection test (`test_get_sequence_by_id_wrong_user`)

**Files modified:**
- `src/melting/core/dao/contact_tracking_dao.py` - Added user_id to get_sequence_by_id, update_sequence, delete_sequence, get_enrolled_contacts
- `src/melting/core/sequence_manager.py` - Updated all methods to require and pass user_id
- `src/melting/api/routes/sequences.py` - Pass current_user.user_id to all manager calls
- `src/melting/core/contact_relationship_manager.py` - Updated sequence_manager calls

---

## P1 - High Priority: Frontend-Backend Gaps

### 1. Draft Regeneration (AI Regenerate Button)
**Location:** `frontend/src/components/messaging/MessageComposer.tsx:413-421`

**Current state:** Button visible with `<Sparkles>` icon but onClick is empty TODO comment

**Backend status:** LLM infrastructure exists (`src/melting/core/llm/`), may need endpoint

**Work required:**
- [ ] Create/verify backend endpoint for draft regeneration
- [ ] Wire up frontend button to API
- [ ] Add loading state handling

### 2. Save Draft Feature
**Location:** `frontend/src/components/messaging/MessageComposer.tsx:123-126`

**Current state:** `handleSaveDraft()` just closes modal without saving

**Decision needed:** Is draft persistence wanted? Options:
- **Option A**: Implement full draft save to backend
- **Option B**: Remove the button if not needed

### 3. Job Enrichment on Pipeline Page
**Location:** `frontend/src/pages/PipelinePage.tsx:325-336`

**Current state:** "Enrich Details" button uses stub handler (console.log + fake delay)

**Working implementation exists:** `frontend/src/components/company/JobsTab.tsx:60-71` uses `useEnrichJob` hook correctly

**Fix:** Import and use `useEnrichJob` hook with callback to update selected job state

```tsx
// Should be:
const { enrichJob, isEnriching } = useEnrichJob((enrichedJob) => {
  setSelectedJob(enrichedJob);
  refetchJobs();
});
```

### 4. Sequence Metadata in Outreach
**Location:** `frontend/src/hooks/useCompanyOutreach.ts:181-182`

**Current state:** Hardcoded values instead of actual sequence data:
```typescript
total_steps: 3, // TODO: Get from sequence
sequence_name: 'Outreach Sequence', // TODO: Get from sequence
```

**Fix:** Fetch actual sequence data and populate these fields

---

## P2 - Medium Priority: Unimplemented Features

### 1. Signals Section (Company Intelligence Feed)
**Location:** `frontend/src/pages/DashboardPage.tsx:32-33`

**What it is:** Funding/hiring news feed for tracked companies

**Current state:**
- Passes empty array `signals={[]}`
- Shows "No recent signals" empty state
- Comment: `// Signals are not yet implemented in v2 backend - show empty state`

**Backend needed:** Endpoint to aggregate company news/signals

**Frontend needed:**
- Wire up data fetching
- Implement button handlers in `SignalsSection.tsx`:
  - "View company" button (line 127-130)
  - "Track company" button (line 132-135)
  - "View all" button (line 221-224)

### 2. Inbox Monitoring (Response Detection)
**V1 Location:** `src/melting/core/outreach/inbox_monitoring.py`

**What it does:**
- Scheduled task (every 3 hours via APScheduler)
- Scans Gmail inbox for responses from contacts in active sequences
- Updates contact enrollment status to "responded"

**Why deferred:** Background automation, not core functionality

**Implementation path:**
- Add to `tasks/` directory
- Schedule via APScheduler in `tasks/scheduler.py`
- Use existing `contact_relationship_manager.process_inbox_responses()` method

### 3. Notifications System
**V1 Location:** `src/melting/core/dao/notifications_dao.py`

**What it does:** User notifications (response detected, application approved, etc.)

**Implementation path:**
- Add `notifications` table to schema
- Add `notifications_dao.py`
- Integrate with relevant managers

---

## P3 - Low Priority: Deferred Features

### 1. Sourcing Manager (Company Discovery)
**V1 Location:** `src/melting/core/sourcing/sourcing_manager.py`

**What it does:**
- Receives discovered companies from startups.gallery scraper via webhook
- For each company: create/find → Apollo enrich → queue job discovery
- Waits for job scrapes to complete
- Creates "daily intelligence report" with stats

**Why deferred:** Automated discovery feature, not core CRUD. Users can manually add companies.

**Implementation path:**
```python
# tasks/company_sourcing.py
async def process_discovered_companies(companies: List[Dict]) -> Dict:
    """Process discovered companies - called by webhook."""
    for company_data in companies:
        company = await company_manager.create(company_data["domain"])
        await company_manager.find_jobs(company_id=company["id"])
```

### 2. Template Favorites/System Templates
**V1 had:**
- System templates (shared across all users)
- User can hide system templates
- User can favorite templates

**V2 simplified to:**
- All templates are user-owned
- Usage-based sorting (most used first)
- No favorites/hidden complexity

**Decision:** Likely not needed - usage sorting achieves similar goal

---

## Intentional NotImplementedError (Not Bugs)

These are intentional design patterns, not missing features:

| File | Line | Purpose |
|------|------|---------|
| `infra/client_rate_limiter.py` | 197 | Forces use of `acquire_for_user()` instead of `acquire()` for PerUserRateLimiter |
| `core/llm/langchain_wrapper.py` | 86, 183 | Unsupported LangChain methods (streaming, async streaming) |

---

## Code Quality: Pass Statements

These `pass` statements are valid patterns (abstract methods, exception handling, etc.):

| File | Context |
|------|---------|
| `infra/client_rate_limiter.py:24,29` | Abstract base class methods |
| `infra/logging.py:26,48,167` | Exception handling, class definitions |
| `core/utils/datetime_utils.py:35,77` | Exception handling |
| `core/usage_tracking/base_usage_tracker.py:29` | Abstract method |
| `core/llm/providers/base.py:32,48` | Abstract base class methods |

---

## Summary by Priority

| Priority | Count | Items |
|----------|-------|-------|
| P0 | 0 | ~~Sequences IDOR vulnerability~~ ✅ RESOLVED |
| P1 | 4 | Draft regeneration, Save draft, Pipeline enrichment, Sequence metadata |
| P2 | 3 | Signals section, Inbox monitoring, Notifications |
| P3 | 2 | Sourcing manager, Template favorites |

---

## Next Steps

1. ~~**Immediate (P0):** Fix Sequences IDOR vulnerability before multi-user deployment~~ ✅ DONE
2. **Short-term (P1):** Wire up existing backend functionality to frontend
3. **Medium-term (P2):** Implement Signals section for company intelligence
4. **Long-term (P3):** Evaluate need for sourcing automation
