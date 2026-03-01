---
name: melting-tools-guide
description: Reference guide for all Melting MCP tools organized by workflow. Activates when the user asks what tools are available, how to use a specific tool, what Melting can do, or needs help understanding the MCP tool capabilities. Covers company management, job pipeline, contacts, outreach, auto-apply, resume tailoring, cover letters, signals, and user profile tools.
---

# Melting Tools Guide

Quick reference for all Melting MCP tools. Use this to understand what's available and when to use each tool.

## Workflows Overview

Melting tools are organized around 8 workflows:

| Workflow | Tools | When to Use |
|----------|-------|-------------|
| **Companies** | search, create, track, get report | Finding and researching target companies |
| **Jobs** | discover, track, enrich, get details | Finding and managing job listings |
| **Applications** | form structure, fill, submit, resume, cover letter | Applying to jobs via Chrome extension |
| **Contacts** | discover, track, enrich | Finding people to reach out to |
| **Outreach** | sequences, drafts, send email | Email campaigns and follow-ups |
| **Signals** | hot companies, recent signals | Market intelligence for targeting |
| **Research** | reports, news | Deep company research |
| **Profile** | get/update profile, resume text | Your job search preferences |

## Key Tool Patterns

### Search Before Create
Always search for a company before creating: `search_companies` → `create_company` only if not found. Same for contacts — check `get_company_contacts` before `discover_contacts`.

### Discovery is Async
`discover_jobs` triggers a background scraper. **Wait 30 seconds** before calling `get_company_jobs` to check results.

### Context Before Action
Call `get_user_profile` before any matching, outreach, or application work. Call `get_company_report` before generating a new report.

### Drafts Before Sends
All outreach goes through drafts first: `save_message_draft` → user reviews → `send_email`. Never send without a draft.

### Extension Required for Auto-Apply
Call `get_extension_status` before any form filling. If not connected, skip auto-apply gracefully.

## Tool Details

See **references/tool-catalog.md** for the complete catalog with parameters, return values, and usage notes for all 40+ tools.

## Common Sequences

### "I want to target a new company"
1. `search_companies(query)` → `update_company(action="track")`
2. `get_company_report_prompt` → web search → `save_company_report`
3. `discover_jobs(company_id)` → wait 30s → `get_company_jobs`
4. `discover_contacts(company_id, title_keywords)` → `update_contact(action="track")`

### "Apply to my saved jobs"
1. `get_tracked_jobs(status="saved")` → `get_extension_status`
2. Per job: `fetch_job_posting` → `get_form_structure` → `fill_form_fields`
3. Optional: `get_resume_context` → `save_tailored_resume` (dynamic resume)
4. Optional: `get_cover_letter_context` → `save_cover_letter` (if form has CL field)

### "Set up outreach for a company"
1. `get_company_contacts` → select 3-5 relevant contacts
2. `update_contact(action="track")` → `enrich_contact` (get email)
3. `create_sequence(steps=[...])` → `update_enrollment(action="enroll")`
4. `get_outreach_inbox` → `save_message_draft` (refine) → user sends

### "What's new in the market?"
1. `get_hot_companies(days=14)` → `get_recent_signals(days=14)`
2. Score fit against `get_user_profile`
3. Track matches: `update_company(action="track")` → `update_job(action="track")`
