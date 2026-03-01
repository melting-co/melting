---
name: melting-daily-routine
description: Orchestrates a complete daily job search routine using Melting MCP tools. Activates when the user wants to run their daily job search, do a daily check-in, or ask what they should do today. Runs four phases in sequence — scan signals for new companies, discover new jobs at tracked companies, apply to saved jobs, and review outreach drafts. Provides a combined summary at the end.
---

# Daily Routine

Run your complete daily job search in one go. Four phases, fully autonomous, combined summary at the end.

## Prerequisites

1. Call `get_user_profile` to load all preferences
2. Call `get_tracked_companies` to get the current company list
3. Call `get_tracked_jobs(status="saved")` to see pending applications
4. Call `get_outreach_inbox` to see pending drafts and replies

Print a quick status:
```
Daily check-in:
- Tracking N companies
- M saved jobs pending application
- P outreach drafts to review, Q new replies
```

## Phase 1: Scan Signals

Check the market for new opportunities.

1. Call `get_hot_companies(days=7)` and `get_recent_signals(days=7)`
2. For each hot company NOT already tracked:
   - Score fit against profile (roles, locations, stages, industries)
   - If good fit: call `update_company(company_id, action="track")`
   - Call `get_company_jobs(company_id)` and track matching jobs
3. Print: `Signals: X new companies tracked, Y jobs tracked`

Skip this phase if there are no new signals.

## Phase 2: Discover Jobs

Refresh job listings at tracked companies.

1. For each tracked company, call `get_company_jobs(company_id)` and check `last_discovered_at`
2. For stale companies (>24h), trigger discovery in **batches of 4**:
   - Call `discover_jobs` for up to 4 companies
   - **Wait 30 seconds**
   - Call `get_company_jobs` to collect results
3. Match all jobs (new and existing) against profile, track matches
4. Print: `Discovery: X companies refreshed, Y new jobs tracked`

## Phase 3: Apply to Jobs

Fill application forms for saved jobs.

1. Call `get_extension_status` — if not connected, skip this phase with a note
2. For each saved job, grouped by company:
   - Load company context opportunistically (report, news, signals)
   - Enrich the job if needed (`fetch_job_posting` → `update_job_details`)
   - Assess fit — skip poor matches
   - Open form (`get_form_structure`), fill fields (`fill_form_fields`)
   - Handle conditional fields (up to 3 rounds)
   - Generate cover letter if the form has a cover letter field
   - Leave form open in Chrome tab — do NOT submit
3. Print: `Applications: X forms filled, Y skipped, Z failed`

If no saved jobs, skip this phase.

## Phase 4: Review Outreach

Refine drafts and respond to replies.

1. For each pending draft, grouped by company:
   - Load company context (report, news, signals)
   - Load contact details and conversation history
   - Refine the draft (Step 1: personalized intro under 150 words; Step 2+: short bump under 100 words)
   - Save via `save_message_draft`
2. For each new reply:
   - Load full conversation thread
   - Draft a response (under 100 words, match conversation tone)
   - Save via `save_message_draft`
3. Print: `Outreach: X drafts refined, Y replies drafted`

If inbox is empty, skip this phase.

## Combined Summary

Print a combined daily summary:

### Daily Summary

| Phase | Action | Count | Notes |
|-------|--------|-------|-------|
| Signals | New companies tracked | X | [company names] |
| Signals | New jobs tracked | Y | From signal companies |
| Discovery | Companies refreshed | Z | Batched in groups of 4 |
| Discovery | New jobs tracked | W | Matched to profile |
| Applications | Forms filled | A | Open in Chrome tabs |
| Applications | Skipped/failed | B | Poor fit or errors |
| Outreach | Drafts refined | C | Ready for review |
| Outreach | Replies drafted | D | Ready for review |

**Next steps:**
- Review filled applications in Chrome tabs and submit
- Review outreach drafts in the Melting UI or ask me to send specific ones
- Run `melting-hunt` to pursue any new companies in depth

## Execution Guidelines

- **Fully autonomous**: Run all four phases without stopping. No per-item approval.
- **Phase order matters**: Signals → Discovery → Apply → Outreach. New companies from signals get discovered in Phase 2, and new jobs get applied to in Phase 3.
- **Skip empty phases**: If a phase has nothing to process, print a one-line skip note and move on.
- **Resilient**: If any individual item fails, log it and continue.
- **Batch discovery strictly**: Max 4 concurrent `discover_jobs` calls, 30-second wait between batches.
- **Fill, don't submit**: Applications are filled but not submitted — user reviews and submits manually.
- **Drafts, don't send**: Outreach is saved as drafts — user reviews and sends.
- **Combined summary**: Always end with one unified summary table covering all phases.
