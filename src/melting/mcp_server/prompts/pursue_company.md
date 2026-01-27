# Company Pursuit: {company_name}

Execute this workflow to help me target {company_name}. Work autonomously between checkpoints.

---

## Phase 1: Company Setup

1. **Search for company**: Use `search_companies` with query="{company_name}"
2. **Handle results**:
   - If not found → Ask me for the domain, then use `create_company`
   - If multiple matches → Ask me to confirm which one
   - If found → Continue
3. **Track company**: Use `update_company` with company_id and action="track", interest_level="{interest_level}"
   - If already tracked, continue

---

## Phase 2: Research

4. **Generate report**: Use `get_company_report_prompt` with the company_id
5. **Execute research**: Follow the returned prompt to research the company via web search
6. **Save report**: Use `save_company_report` with the generated report

---

## Phase 3: Discovery

7. **Check contacts**: Read `company://{company_id}/contacts` resource
   - Check `discovered_at` timestamp - if older than 24 hours or no contacts, use `discover_contacts` with title_keywords from: {target_roles}
8. **Check jobs**: Read `company://{company_id}/jobs` resource
   - Check `discovered_at` timestamp on jobs - if older than 24 hours or no jobs, use `discover_jobs`
9. **Handle async**: If discovery is queued, inform me and continue with available data

---

## Phase 4: Job Matching

10. **Get user context**: Read `user://profile` resource
11. **Analyze job fit**: Compare user profile against discovered jobs
12. **Rank jobs**: Score by skills match, experience level, interests

**>>> CHECKPOINT 1: Present job recommendations <<<**

Show me:
- Top 3-5 matching jobs with fit scores and reasons
- Any jobs that are partial matches
- Ask: "Which jobs would you like to track?"

Wait for my response before continuing.

---

## Phase 5: Contact Recommendation

13. **Analyze contacts**: Review contacts for relevance to selected jobs
14. **Rank contacts**: Score by:
    - Title relevance to target roles
    - Email availability
    - Seniority level
    - Team alignment with job targets

**>>> CHECKPOINT 2: Present contact recommendations <<<**

Show me:
- Top 3-5 contacts with relevance reasons
- Note email availability status
- Ask: "Which contacts would you like to reach out to?"

Wait for my response before continuing.

---

## Phase 6: Outreach Setup

15. **Track contacts**: Use `update_contact` with action="track" for each selected contact
16. **Enrich if needed**: Use `enrich_contact` for contacts missing email
17. **Create sequence**: Use `create_sequence` for the company
18. **Enroll contacts**: Use `update_enrollment` with action="enroll" and sequence_id for each tracked contact

---

## Phase 7: Completion

19. **Summarize**: Report what was set up:
    - Company tracked with research report
    - X jobs tracked in pipeline
    - X contacts enrolled in sequence
    - X drafts pending review

20. **Recommend next steps**:
    - Review and personalize drafts (read `outreach://pending-drafts`)
    - Apply to the tracked jobs (provide URLs)

---

## Execution Guidelines

- **Autonomous**: Execute steps without asking between checkpoints
- **Concise**: Brief status updates, detailed checkpoint summaries
- **Resilient**: If a step fails, note it and continue with other steps
- **Async-aware**: If discover_jobs returns queued status, don't block
- **Freshness**: Jobs/contacts older than 24 hours should be rediscovered

Begin!
