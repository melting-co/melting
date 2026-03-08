---
name: melting-tools-guide
description: Reference guide for all Melting MCP tools organized by workflow. Activates when the user asks what tools are available, how to use a specific tool, what Melting can do, or needs help understanding the MCP tool capabilities. Covers company management, job pipeline, contacts, outreach, auto-apply, resume tailoring, cover letters, signals, and user profile tools.
---

# Melting Tools Guide

Quick reference for all Melting MCP tools — what to use, when, and how.

## Quick Reference Card

30-second lookup — find the right tool fast:

| I want to... | Tool | Key Param |
|--------------|------|-----------|
| Find a company | `search_companies` | `query` |
| Add a new company | `create_company` | `domain` |
| Track/untrack a company | `update_company` | `action="track"` |
| Get company details | `get_company` | `company_id` |
| See all my companies | `get_tracked_companies` | — |
| Research a company | `get_company_report_prompt` → web search → `save_company_report` | `company_id` |
| Check existing research | `get_company_report` | `company_id` |
| Find jobs at a company | `discover_jobs` (async, wait 30s) | `company_id` |
| See discovered jobs | `get_company_jobs` | `company_id` |
| Track a job | `update_job` | `action="track"` |
| See my tracked jobs | `get_tracked_jobs` | `status` filter |
| Enrich a job posting | `fetch_job_posting` → `update_job_details` | `url`, `job_id` |
| Find contacts | `discover_contacts` | `company_id`, `title_keywords` |
| See contacts at company | `get_company_contacts` | `company_id` |
| Track a contact | `update_contact` | `action="track"` |
| Get contact's email | `enrich_contact` | `contact_id` |
| Set up outreach | `create_sequence` → `update_enrollment` | `company_id`, `steps` |
| Write/edit a draft | `save_message_draft` | `contact_id`, `subject`, `body` |
| Send an email | `send_email` | `contact_id`, `subject`, `body` |
| Check outreach inbox | `get_outreach_inbox` | — |
| Apply to a job | `get_form_structure` → `fill_form_fields` → `submit_application` | `job_id`, `tab_id` |
| Check extension | `get_extension_status` | — |
| Tailor resume | `get_resume_context` → `save_tailored_resume` | `job_id`, `sections` |
| Write cover letter | `get_cover_letter_context` → `save_cover_letter` | `job_id`, `text` |
| See market signals | `get_recent_signals` or `get_hot_companies` | `days` |
| Get my profile | `get_user_profile` | — |

## Decision Trees

When you're unsure which tool to use, follow these trees:

### "I have a company name"

```
search_companies(query)
  ├── Found? → get_company(company_id) → use it
  └── Not found?
        └── search_companies(query, include_apollo=True)
              ├── Found? → use it
              └── Not found? → ask user for domain → create_company(domain)
```

### "I want jobs at this company"

```
get_company(company_id) → check career_page_url
  ├── Has career_page_url?
  │     └── get_company_jobs(company_id) → check last_discovered_at
  │           ├── < 24 hours → Jobs are fresh, use them
  │           ├── > 24 hours → discover_jobs(company_id) → wait 30s → get_company_jobs
  │           └── > 30 days → Re-search career pages first, then discover
  └── No career_page_url?
        └── WebSearch "{company} careers" → find ATS URL → update_company → discover_jobs
```

### "I want to reach out to someone"

```
get_company_contacts(company_id)
  ├── Has contacts? → pick relevant ones
  └── No contacts? → discover_contacts(company_id, title_keywords)
        ↓
update_contact(action="track") → enrich_contact (get email)
        ↓
Has email?
  ├── Yes → create_sequence → update_enrollment(action="enroll")
  │         → get_outreach_inbox → save_message_draft (refine) → send_email
  └── No → Track only, skip outreach
```

### "I want to apply to a job"

```
get_extension_status
  ├── Connected?
  │     └── get_form_structure(job_id)
  │           ├── Form found? → fill_form_fields → submit_application
  │           └── No form? → Track job only
  └── Not connected? → Skip auto-apply, track job only
```

### "What should I work on today?"

```
get_hot_companies(days=14) → get_recent_signals(days=7)
  → Score against get_user_profile
  → Track promising companies: update_company(action="track")
  → Check get_outreach_inbox for pending drafts/replies
  → Check get_tracked_jobs(status="saved") for jobs to apply to
```

## Tool Catalog

### Company Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `search_companies` | Search by name. Try without Apollo first. | `query`, `include_apollo` (default False) |
| `get_company` | Get company details (funding, tech stack, career page). | `company_id` |
| `create_company` | Create by domain. Returns existing if duplicate. Auto-enriched. | `domain` |
| `update_company` | Track, update career pages/notes/interest, or untrack. | `company_id`, `action`, `interest_level`, `career_page_url`, `alternative_sources` |
| `get_tracked_companies` | List tracked companies. | `interest_level` filter, `limit` |
| `get_pursuit_status` | Aggregated progress — job counts by status, contacts by temperature. | `company_id` |

### Research Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_company_report` | Check for existing report. **Always check first.** | `company_id` |
| `get_company_report_prompt` | Get prompt template for generating a report. | `company_id` or `domain` |
| `save_company_report` | Save generated report JSON. | `company_id`, `report` |
| `get_company_news` | Get saved news articles. | `company_id`, `limit` |
| `save_news_tldr` | Save a news article TLDR. Deduped by URL. | `company_id`, `article_url`, `headline`, `tldr`, `published_date` |

### Job Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `discover_jobs` | Trigger async scraper. **Wait 30s+.** Large companies take 10-20 min. | `company_id` |
| `get_company_jobs` | Get discovered jobs. Check `last_discovered_at` for staleness. | `company_id`, `department`, `active_only` |
| `get_tracked_jobs` | List tracked jobs with filters. | `status`, `company_id`, `limit` |
| `get_job` | Get job details and activity timeline. | `job_id` |
| `update_job` | Track, update status/notes, or untrack. | `job_id`, `action`, `status`, `notes` |
| `fetch_job_posting` | Fetch job posting content. **Call `update_job_details` after.** | `url` |
| `update_job_details` | Save extracted job data (description, requirements, salary). | `job_id`, `description` (required), plus optional fields |

### Application Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_extension_status` | Check Chrome extension connection. **Call before form ops.** | — |
| `get_form_structure` | Open application page, extract form fields. | `job_id`, `url` (optional) |
| `fill_form_fields` | Fill form fields. Check `new_fields` for conditional fields. **Always include `label`.** | `job_id`, `tab_id`, `fields` (list) |
| `submit_application` | Submit filled form. **Irreversible.** | `job_id`, `tab_id` |

### Resume & Cover Letter Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_resume_context` | Get job details, raw resume, and cached tailored resume. | `job_id` |
| `save_tailored_resume` | Save structured resume sections. Auto-attached during form filling. | `job_id`, `sections`, `preset`, `style` |
| `get_tailored_resume_preview` | Preview as text + PNG. Requires `save_tailored_resume` first. | `job_id` |
| `get_cover_letter_context` | Get context for writing cover letter. Check `cached_cover_letter`. | `job_id` |
| `save_cover_letter` | Save cover letter text. | `job_id`, `text` |

### Contact Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `discover_contacts` | Trigger discovery via Apollo. **Only if no contacts exist.** Uses credits. | `company_id`, `title_keywords` (list) |
| `get_company_contacts` | Get discovered contacts. **If count=0, call `discover_contacts`.** | `company_id`, `title_filter`, `limit` |
| `get_tracked_contacts` | List tracked contacts with filters. | `company_id`, `temperature`, `is_starred`, `is_enrolled`, `limit` |
| `get_contact` | Get contact details, company info, relationship data. | `contact_id` |
| `update_contact` | Track, update temperature/notes/tags, or untrack. | `contact_id`, `action`, `temperature`, `notes`, `tags` |
| `enrich_contact` | Fetch email/phone/LinkedIn via Apollo. Uses credits. | `contact_id` |

### Outreach Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_outreach_inbox` | Get pending drafts and new replies. | — |
| `get_contact_conversation` | Full email thread. Returns `gmail_thread_id` for replying. | `contact_id` |
| `save_message_draft` | Save email draft. Works for sequence steps and one-offs. | `contact_id`, `subject`, `body` |
| `send_email` | Send email. Sends pending draft if exists. | `contact_id`, `subject`, `body`, `gmail_thread_id`, `attach_resume` |
| `get_templates` | List email templates with `{{variable}}` placeholders. | `category`, `channel`, `search` |

### Sequence Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `create_sequence` | Create outreach sequence with steps. | `company_id`, `name`, `steps` (list), `status` |
| `get_sequence` | Get sequence by ID or company. One per company. | `sequence_id` or `company_id` |
| `get_enrolled_contacts` | List contacts in sequence with current step. | `sequence_id` |
| `update_enrollment` | Enroll, unenroll, pause, or resume. Enrolling generates step 1 draft. | `contact_id`, `action`, `sequence_id` (required for enroll) |

### Signal Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_recent_signals` | Recent funding/hiring/news signals across all companies. | `days`, `signal_type`, `category`, `limit` |
| `get_company_signals` | Signals for one company. Great for outreach talking points. | `company_id`, `limit` |
| `get_hot_companies` | Companies ranked by signal activity. Best outreach targets. | `days`, `limit` |
| `create_signal` | Save a new signal (funding, hire, news). Auto-deduped by `source_url`. | `company_id`, `company_name`, `category`, `signal_type`, `source`, `source_url`, `title`, `signal_date`, `data` |

### User Profile Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_user_profile` | Get profile and preferences. **Call frequently.** Lightweight (~500 tokens). | — |
| `get_resume_text` | Get raw resume text (2-5K tokens). | — |
| `update_user_profile` | Update profile fields. Supports partial updates. | `updates` (dict) |

## Key Patterns

### Search Before Create
Always search for a company before creating: `search_companies` → `create_company` only if not found. Same for contacts — check `get_company_contacts` before `discover_contacts`.

### Discovery is Async
`discover_jobs` triggers a background scraper. **Wait 30 seconds** before checking `get_company_jobs`. Large companies take 10-20 minutes. **Never retrigger** — it hits a 24-hour cooldown.

### Context Before Action
Call `get_user_profile` before any matching, outreach, or application work. Call `get_company_report` before generating a new report.

### Drafts Before Sends
All outreach goes through drafts first: `save_message_draft` → user reviews → `send_email`. Never send without a draft.

### Extension Required for Auto-Apply
Call `get_extension_status` before any form filling. If not connected, skip auto-apply gracefully.

### Credits Cost Money
`discover_contacts`, `enrich_contact`, and `search_companies(include_apollo=True)` use Apollo API credits. Don't call unnecessarily — always check existing data first.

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
