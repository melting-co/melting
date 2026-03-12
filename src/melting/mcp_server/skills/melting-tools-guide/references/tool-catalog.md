# Tool Catalog

Complete reference for all Melting MCP tools, grouped by category.

---

## Company Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `search_companies` | Search by name. Call with `include_apollo=False` first; only retry with `True` if no results. Apollo results include `domain` — pass to `update_company(domain=...)` to auto-create. | `query`, `include_apollo` (default False) |
| `get_company` | Get company details including enrichment data (funding, tech stack). | `company_id` |
| `create_company` | Create by domain. Returns existing record if already exists. Auto-enriched via Apollo. | `domain` |
| `update_company` | Track, update interest level/notes/career pages, or untrack. Accepts `domain` instead of `company_id` for Apollo results (auto-creates company). | `company_id` or `domain`, `action` (track/update/untrack), `interest_level`, `notes`, `career_page_url`, `alternative_sources` |
| `get_tracked_companies` | List tracked companies with details. | `interest_level` (filter), `limit` |
| `get_pursuit_status` | Aggregated progress at a company — job counts by status, contact counts by temperature. | `company_id` |

## Research Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_company_report` | Check for existing report. **Always check before generating.** | `company_id` |
| `get_company_report_prompt` | Get prompt template for generating a NEW report. Only use if no report exists or user wants regeneration. | `company_id` or `domain` |
| `save_company_report` | Save generated report. | `company_id`, `report` (JSON object) |
| `get_company_news` | Get saved news articles, most recent first. | `company_id`, `limit` |
| `save_news_tldr` | Save a news article TLDR. Updates if URL already exists. | `company_id`, `article_url`, `headline`, `tldr`, `published_date` |

## Job Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_tracked_jobs` | List tracked jobs with filters. | `status`, `company_id`, `limit` |
| `get_job` | Get job details, status, activity timeline. | `job_id` |
| `update_job` | Track, update status/notes, or untrack. | `job_id`, `action` (track/update/untrack), `status`, `notes` |
| `get_company_jobs` | Get all discovered jobs at a company. Check `last_discovered_at` for staleness (>24h = stale, >30 days = re-search career pages). | `company_id`, `department`, `active_only` |
| `discover_jobs` | Trigger async job discovery via scraper. **Wait 30+ seconds.** Large companies take 10-20 minutes. | `company_id` |
| `fetch_job_posting` | Fetch job posting content for extraction. Auto-detects ATS type. **Must call `update_job_details` after.** | `url` |
| `update_job_details` | Save extracted job data (description, requirements, salary, etc.). | `job_id`, `description` (required), plus optional fields |
| `save_extracted_jobs` | **DEPRECATED** — Do not use. Scraper handles all extraction automatically. | `company_id`, `jobs` (list), `career_page_url` |

## Application Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_extension_status` | Check if Chrome extension is connected. **Call before any form operations.** | None |
| `get_form_structure` | Open application page, extract form fields. Returns `fields`, `tab_id`, `submit_button`. | `job_id`, `url` (optional override) |
| `fill_form_fields` | Fill form fields. Check `new_fields` for conditional fields. **Always include `label`.** | `job_id`, `tab_id`, `fields` (list) |
| `submit_application` | Submit filled form. **Irreversible — confirm with user first.** | `job_id`, `tab_id` |

## Resume Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_resume_context` | Get job details, raw resume text, and any cached tailored resume. | `job_id` |
| `save_tailored_resume` | Save structured resume sections. Auto-attaches during form filling. | `job_id`, `sections` (JSON), `preset`, `style` |
| `get_tailored_resume_preview` | Preview as text + PNG image. Requires `save_tailored_resume` first. | `job_id` |

## Cover Letter Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_cover_letter_context` | Get context for writing cover letter. Check `cached_cover_letter`. | `job_id` |
| `save_cover_letter` | Save cover letter text. Invalidates any previous PDF. | `job_id`, `text` |

## Contact Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_tracked_contacts` | List tracked contacts with filters. | `company_id`, `temperature`, `is_starred`, `is_enrolled`, `limit` |
| `get_contact` | Get contact details, company info, relationship data. | `contact_id` |
| `update_contact` | Track, update (temperature, notes, tags), or untrack. | `contact_id`, `action`, `temperature`, `notes`, `tags`, etc. |
| `enrich_contact` | Fetch additional data (email, phone, LinkedIn) via Apollo. Uses credits. | `contact_id` |
| `get_company_contacts` | Get discovered contacts at a company. **If count=0, call `discover_contacts`.** | `company_id`, `title_filter`, `limit` |
| `discover_contacts` | Trigger contact discovery via Apollo. **Only if no contacts exist.** Uses credits. | `company_id`, `title_keywords` (list) |

## Outreach Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_templates` | List email templates with `{{variable}}` placeholders. | `category`, `channel`, `search` |
| `save_message_draft` | Save email draft for a contact. Works for sequence steps and one-offs. | `contact_id`, `subject`, `body`, `template_id` |
| `send_email` | Send email to contact. Sends pending draft if exists, or new email. | `contact_id`, `subject`, `body`, `external_thread_id`, `attach_resume` |
| `get_outreach_inbox` | Get pending drafts and new replies. | None |
| `get_contact_conversation` | Full email thread history. Returns `external_thread_id` for replying. | `contact_id` |

## Sequence Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_sequence` | Get sequence by ID or company. One sequence per company. | `sequence_id` or `company_id` |
| `create_sequence` | Create outreach sequence with steps. Start with `status="draft"`. | `company_id`, `name`, `steps` (list), `status` |
| `get_enrolled_contacts` | List contacts in a sequence with current step. | `sequence_id` |
| `update_enrollment` | Enroll, unenroll, pause, or resume a contact. Enrolling generates step 1 draft. | `contact_id`, `action`, `sequence_id` (required for enroll) |

## Signal Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_recent_signals` | Recent funding/hiring/news signals. | `days`, `signal_type`, `category`, `limit` |
| `get_company_signals` | All signals for a specific company. Good for outreach talking points. | `company_id`, `limit` |
| `get_hot_companies` | Companies ranked by signal activity. Best outreach targets. | `days`, `limit` |

## User Profile Tools

| Tool | Purpose | Key Parameters |
|------|---------|----------------|
| `get_user_profile` | Get profile and preferences. **Call frequently for personalization.** Lightweight (~500 tokens). | None |
| `get_resume_text` | Get raw resume text (2-5K tokens). Use for onboarding/resume parsing. | None |
| `update_user_profile` | Update profile fields. Supports partial updates. | `updates` (dict of fields) |
