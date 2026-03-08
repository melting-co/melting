# Hunt Company: {company_name}

Full company pursuit — research, discover jobs and contacts, apply to matching jobs, and set up outreach sequences. All autonomous after confirming the target company.

---

## Phase 1: Company Setup

1. **Search for the company**: Call `search_companies(query="{company_name}")`.
2. **Handle results**:
   - If one clear match: use it.
   - If multiple results: pick the best match by name.
   - If no results: call `search_companies(query="{company_name}", include_apollo=True)` to search Apollo.
   - If still no results: ask the user for the company domain, then call `create_company(domain=...)`.
3. **Confirm with the user**: Print the company name, domain, and description. Ask: "Is this the right company?"
4. **Track the company**: Call `update_company(company_id=..., action="track", interest_level="{interest_level}")`.

**This is the only checkpoint.** Everything after this runs autonomously.

---

## Phase 2: Research

1. **Check for existing report**: Call `get_company_report(company_id=...)`.
2. **If report exists**: Print: `Research — Existing report found` and move on.
3. **If no report exists** — generate one:
   - Call `get_company_report_prompt(company_id=...)` to get the research prompt.
   - **Search the web** for current information (run multiple searches: company overview, funding rounds, leadership team, recent news, culture/glassdoor reviews).
   - Structure findings as JSON:

```json
{
  "executive_summary": "2-3 paragraph overview",
  "key_facts": {
    "founded": "Year",
    "headquarters": "Location",
    "employees": "Approximate count",
    "funding_total": "Total funding",
    "revenue": "Revenue or ARR if known"
  },
  "leadership": "Key executives and founders with backgrounds",
  "products_technology": "Products, tech stack, technical differentiators",
  "funding_investors": "Funding history, key investors, recent rounds",
  "customers_use_cases": "Notable customers and target market",
  "market_competition": "Competitive landscape and market position",
  "culture": "Company culture, values, perks, work environment",
  "strategic_outlook": "Recent news, strategic direction, growth trajectory",
  "sources": ["URLs used for research"]
}
```

   - Call `save_company_report(company_id=..., report=...)` to save.
   - Print a brief summary: `Research — Report generated` followed by key facts (HQ, size, funding, 1-line what-they-do).

---

## Phase 3: Discovery

### Contacts
1. Call `get_company_contacts(company_id=...)` to check existing contacts.
2. If count is 0: Call `discover_contacts(company_id=..., title_keywords=[...])` using keywords derived from {target_roles} (e.g., "engineering", "software", "cto" for engineering roles).
3. Print: `Contacts — Discovered N contacts`

### Jobs
1. Call `get_company(company_id=...)` to check `career_page_url`
2. Call `get_company_jobs(company_id=...)` to check `last_discovered_at`

| Condition | Action |
|-----------|--------|
| No `career_page_url` | WebSearch for career pages, save with `update_company`, then discover |
| `last_discovered_at` > 30 days | Re-search for career pages (URLs may have changed), save with `update_company`, then discover |
| `last_discovered_at` > 24 hours or null | Call `discover_jobs(company_id=...)` |
| `last_discovered_at` < 24 hours | Skip — jobs are fresh |

When finding career pages via WebSearch:
- Prefer ATS URLs as `career_page_url`: `boards.greenhouse.io/{slug}`, `jobs.lever.co/{slug}`, `jobs.ashbyhq.com/{slug}`, `*.myworkdayjobs.com/{site}`, `welcometothejungle.com/en/companies/{slug}`
- Set company's own `/careers` page as `alternative_sources`
- Save: `update_company(company_id=..., action="update", career_page_url="...", alternative_sources=[...])`

3. If discovery triggered, **wait 30 seconds** then check `get_company_jobs(company_id=...)`
4. If no jobs yet, they're still processing — continue with other phases, check back later
5. Print: `Jobs — Discovered N open positions`

---

## Phase 4: Job Matching & Auto-Apply

1. **Get your profile**: Call `get_user_profile` for matching context.
2. **Match jobs**: For each job from `get_company_jobs`:
   - Compare title, seniority, location, and remote policy against your profile.
   - If it matches: call `update_job(job_id=..., action="track")` to track it.

3. **Check extension**: Call `get_extension_status`.

4. **If extension is connected** — for each tracked matching job:
   - Call `fetch_job_posting(url=...)` to enrich the job if needed.
   - Call `get_form_structure(job_id=...)` to open the application form.
   - If form found: Call `fill_form_fields(job_id=..., tab_id=..., fields=[...])` mapping profile to form fields.
     - Handle conditional fields (check `new_fields`, fill again, up to 3 rounds).
     - Call `submit_application(job_id=..., tab_id=...)` to submit.
     - Call `update_job(job_id=..., action="update", status="applied")`.
     - Print: `[N/total] Job Title — Applied (X fields filled)`
   - If form not found: Print: `[N/total] Job Title — Tracked (no form found)`
   - On failure: Print: `[N/total] Job Title — Failed (reason)`, continue.

5. **If extension is NOT connected** — for each tracked matching job:
   - Print: `[N/total] Job Title — Tracked (auto-apply skipped: no extension)`

**Field mapping**: Follow the same profile-to-form mapping as the Review Applications prompt — map name, email, phone, location, work auth, demographics, and resume to form fields using exact option values.

---

## Phase 5: Contact & Outreach Setup

1. **Select relevant contacts**: From the discovered contacts, identify people relevant to your target roles:
   - Engineering managers, team leads, directors for engineering roles
   - Recruiters and talent acquisition for any role
   - People in the same function you're targeting
   - Limit to 3-5 most relevant contacts.

2. **Track and enrich contacts**: For each selected contact:
   - Call `update_contact(contact_id=..., action="track")` to track them.
   - Call `enrich_contact(contact_id=...)` to get their email address.

3. **Create outreach sequence**: Call `create_sequence(company_id=..., name="..." , steps=[...])` with:
   - Step 1: Initial outreach (delay_days=0)
   - Step 2: First follow-up (delay_days=3)
   - Step 3: Final follow-up (delay_days=5)

4. **Enroll contacts**: For each tracked contact that has an email:
   - Call `update_enrollment(contact_id=..., sequence_id=..., action="enroll")`.
   - Print: `[N/total] Contact Name (Title) — Enrolled in sequence, draft created`

5. For contacts without email: Print: `[N/total] Contact Name (Title) — Tracked (no email found)`

---

## Phase 6: Summary

Print a comprehensive summary:

### {company_name} — Hunt Complete

| Category | Item | Status | Notes |
|----------|------|--------|-------|
| Research | Company report | Generated | Key: [1-line summary] |
| Job | Senior Engineer | Applied | 12 fields filled |
| Job | Staff Engineer | Tracked | No extension |
| Contact | John Smith (Eng Manager) | Enrolled | Draft created |
| Contact | Jane Doe (Recruiter) | Tracked | No email found |
| Outreach | Sequence created | Active | 3 steps, 2 contacts enrolled |

**Summary:**
- Research: Report generated
- Jobs: X tracked, Y applied, Z failed
- Contacts: A tracked, B enrolled in sequence
- Outreach: C drafts created

**Next steps:** Review outreach drafts in the Melting UI or run `review_outreach` to refine them.

---

## Execution Guidelines

- **One checkpoint only**: Confirm the target company in Phase 1. Everything else runs autonomously.
- **Fully autonomous after confirmation**: Track, apply, enroll, and create drafts without stopping.
- **Status updates**: Print progress per phase and per item.
- **Resilient**: If any step fails (discovery, application, enrichment), log it and continue.
- **Auto-apply is optional**: If the Chrome extension isn't connected, track jobs but skip auto-apply gracefully.
- **Outreach setup**: Create sequences and enroll contacts automatically. Drafts are saved for user review.
- **Summary table**: Always end with a comprehensive summary covering all phases.

---

## DO NOT

- **DO NOT use WebFetch** to read careers page content or extract jobs
- **DO NOT call save_extracted_jobs** — the scraper saves jobs automatically via webhook
- **DO NOT poll repeatedly** if no jobs appear — large companies can take 10-20 minutes, move on and check back

**WebSearch is OK** for finding career page URLs, but **not** for extracting job listings.

Begin!
