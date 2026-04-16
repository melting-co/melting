# Database

Schema reference for Melting. Full schema: `scripts/create_database.sql`

## Global Entities

### companies

Global company records (shared across users).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| name | VARCHAR(255) | Company name |
| domain | VARCHAR(255) | Company domain (unique lowercase index) |
| website | TEXT | Company website |
| career_page_url | TEXT | Careers page URL |
| alternative_sources | TEXT[] | Fallback URLs if primary career page fails |
| logo_url | TEXT | Logo URL |
| description | TEXT | Company description |
| industry | VARCHAR(100) | Industry category |
| company_size | VARCHAR(50) | Size range |
| location | VARCHAR(255) | HQ location |
| jobs_scrape_status | VARCHAR(20) | processing/complete/failed |
| jobs_scrape_error | TEXT | Error from last scrape |
| last_jobs_scrape_at | TIMESTAMPTZ | Last scrape time |
| contact_search_status | VARCHAR(20) | processing/complete/failed |
| apollo_id | VARCHAR(255) | Apollo.io ID |
| enrichment | JSONB | Apollo data: revenue, funding_stage, funding_total, technologies[] |
| enriched_at | TIMESTAMPTZ | Last enrichment time |
| research_status | VARCHAR(20) | processing/complete/failed |
| research_report | JSONB | Claude web search report |
| news_status | VARCHAR(20) | processing/complete/failed |
| blog_url | TEXT | Company blog URL |
| signals | JSONB | funding{}, hiring{}, news[] |
| created_at | TIMESTAMPTZ | Record creation |
| updated_at | TIMESTAMPTZ | Last update |

### jobs

Job listings (global, company-owned).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| company_id | UUID | FK to companies |
| title | VARCHAR(500) | Job title |
| application_url | TEXT | Job listing URL |
| location | VARCHAR(255) | Job location |
| department | VARCHAR(100) | Department |
| seniority | VARCHAR(50) | Level |
| employment_type | VARCHAR(50) | full_time/part_time/contract/intern |
| remote_policy | VARCHAR(50) | remote/hybrid/onsite |
| salary_min | INTEGER | Min salary |
| salary_max | INTEGER | Max salary |
| salary_currency | VARCHAR(3) | Default 'USD' |
| enrichment | JSONB | LLM-extracted: description, requirements[], benefits[], tech_stack[] |
| enrichment_status | VARCHAR(20) | processing/complete/failed |
| source | VARCHAR(50) | greenhouse/lever/ashby/yc/dover/career_page |
| external_id | VARCHAR(255) | Job ID from source platform |
| is_active | BOOLEAN | Still open |
| deactivated_at | TIMESTAMPTZ | When deactivated |
| listing_removed_at | TIMESTAMPTZ | When job disappeared from career page |
| posted_at | TIMESTAMPTZ | When company posted |
| discovered_at | TIMESTAMPTZ | When we found it |

### contacts

People at companies (global, no user_id).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| company_id | UUID | FK to companies |
| first_name | VARCHAR(255) | First name |
| last_name | VARCHAR(255) | Last name |
| email | VARCHAR(255) | Email address |
| linkedin_url | TEXT | LinkedIn URL |
| title | VARCHAR(255) | Job title |
| department | VARCHAR(100) | Department |
| seniority | VARCHAR(50) | Level |
| apollo_id | VARCHAR(255) | Apollo.io ID |
| enrichment | JSONB | Raw Apollo data |
| enriched_at | TIMESTAMPTZ | Last enrichment |
| source | VARCHAR(50) | apollo/linkedin/manual/import |
| discovered_at | TIMESTAMPTZ | When found |

## User Tracking Tables

### company_tracking

User's tracked companies. Composite PK: (user_id, company_id).

| Column | Type | Description |
|--------|------|-------------|
| user_id | UUID | FK to users |
| company_id | UUID | FK to companies |
| interest_level | VARCHAR(20) | interested/priority/paused/not_interested |
| notes | TEXT | User notes |
| tracked_at | TIMESTAMPTZ | When tracked |
| updated_at | TIMESTAMPTZ | Last update |

### job_tracking

User's tracked jobs. Composite PK: (user_id, job_id).

| Column | Type | Description |
|--------|------|-------------|
| user_id | UUID | FK to users |
| job_id | UUID | FK to jobs |
| status | VARCHAR(50) | saved/applied/interviewing/offer/rejected/withdrawn |
| applied_at | TIMESTAMPTZ | When applied |
| interview_date | TIMESTAMPTZ | Next interview date |
| notes | TEXT | User notes |
| offer | JSONB | Offer details: salary, equity, bonus, start_date, deadline |
| form_url | TEXT | Actual application form URL (discovered by extension) |
| application_state | VARCHAR(50) | null/draft/submitted/failed |
| application_submitted_at | TIMESTAMPTZ | When submitted |
| application_draft | JSONB | Saved form values and structure |
| application_error | TEXT | Error if failed |

### contact_tracking

User's tracked contacts + sequence enrollment. Composite PK: (user_id, contact_id).

**Relationship state** (user-controlled):

| Column | Type | Description |
|--------|------|-------------|
| user_id | UUID | FK to users |
| contact_id | UUID | FK to contacts |
| temperature | VARCHAR(20) | cold/warm/hot |
| is_starred | BOOLEAN | Bookmarked |
| notes | TEXT | User notes |
| tags | TEXT[] | Tag array |
| how_we_met | TEXT | How they met |
| can_refer_me | BOOLEAN | Can refer |
| times_contacted | INT | Count of messages sent |
| last_contacted_at | TIMESTAMPTZ | Last outbound message |
| last_response_at | TIMESTAMPTZ | Last inbound response |

**Enrollment state** (system-controlled, nullable = not enrolled):

| Column | Type | Description |
|--------|------|-------------|
| sequence_id | UUID | FK to sequences (NULL = not enrolled) |
| enrollment_status | VARCHAR(20) | draft_pending/awaiting_response/paused |
| current_step | INT | Current sequence step |
| next_step_at | TIMESTAMPTZ | When next step fires |
| draft_message_id | UUID | FK to outreach_messages |
| linkedin_outreach_status | VARCHAR(20) | NULL/connect_sent |
| error_message | TEXT | Error if failed |
| error_count | INT | Consecutive errors |

### interviews

First-class interview tracking.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| job_id | UUID | FK to jobs (nullable) |
| company_id | UUID | FK to companies |
| contact_id | UUID | FK to contacts (nullable) |
| scheduled_at | TIMESTAMPTZ | Interview time |
| duration_minutes | INT | Default 60 |
| location | TEXT | Where |
| interview_type | VARCHAR(30) | Type of interview |
| round_number | INT | Round (default 1) |
| status | VARCHAR(20) | scheduled/completed/cancelled |
| outcome | VARCHAR(20) | Result (after completion) |
| outcome_notes | TEXT | Outcome details |
| prep_notes | TEXT | Preparation notes |
| notes | TEXT | General notes |

## Outreach Tables

### sequences

Outreach campaigns. One per user+company.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| company_id | UUID | FK to companies |
| name | VARCHAR(255) | Sequence name |
| status | VARCHAR(20) | draft/active/paused/completed |
| steps | JSONB | Array: [{step_number, delay_days, template_id, subject_override}] |
| final_response_window_days | INT | Days to wait after last step (default 7) |

### outreach_messages

Sent/draft messages (multi-channel).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| contact_id | UUID | FK to contacts |
| sequence_id | UUID | FK to sequences (nullable) |
| template_id | UUID | FK to outreach_templates (nullable) |
| channel | VARCHAR(20) | email/linkedin/sms |
| direction | VARCHAR(10) | outbound/inbound |
| subject | TEXT | Subject (NULL for LinkedIn/SMS) |
| body | TEXT | Message body |
| attachments | JSONB | File attachments |
| external_message_id | VARCHAR(255) | Channel message ID |
| external_thread_id | VARCHAR(255) | Thread ID |
| sequence_step | INT | Which step generated this |
| status | VARCHAR(20) | draft/queued/sent/delivered/opened/replied/bounced/failed |
| sent_at | TIMESTAMPTZ | When sent |

### outreach_templates

Email/message templates.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| name | VARCHAR(255) | Template name |
| channel | VARCHAR(20) | email/linkedin/sms |
| category | VARCHAR(50) | initial/follow_up/final/custom |
| subject | TEXT | Subject line |
| body | TEXT | Body with {{variables}} |
| variables | JSONB | Variable names list |
| attach_resume | BOOLEAN | Attach resume when sending |
| times_used | INT | Usage count |

## Signal Tables

### signals

Funding/hiring signals from scrapers.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| company_id | UUID | FK to companies (NULL until matched) |
| company_name | VARCHAR(255) | For matching |
| company_domain | VARCHAR(255) | For matching |
| category | VARCHAR(50) | company_funding/company_hiring |
| signal_type | VARCHAR(50) | funding/hiring/news |
| source | VARCHAR(50) | techcrunch/builtin_nyc/yc/venturefizz/startups_gallery |
| source_url | TEXT | Source article URL |
| title | TEXT | Signal headline |
| signal_date | DATE | When it happened |
| data | JSONB | Structured data (amount, round, lead_investor, etc.) |
| processed_at | TIMESTAMPTZ | NULL = unprocessed |

### pending_signals

Raw extracted signals awaiting company resolution.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| company_name/domain/category/signal_type/source/source_url/title/signal_date/data | — | Mirrors signals table |
| company_id | UUID | FK to companies (NULL until resolved) |
| resolved_at | TIMESTAMPTZ | When resolved |
| resolution_method | VARCHAR(20) | search/apollo/manual |
| error_count | INT | Resolution attempts |

### company_news

Article TLDRs for company news discovery.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| company_id | UUID | FK to companies |
| article_url | TEXT | Article URL |
| headline | TEXT | Article headline |
| tldr | TEXT | Claude-generated summary |
| published_date | DATE | Publication date |

## Activity Tables

### job_activities

Timeline of job-related activities.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| job_id | UUID | FK to jobs |
| contact_id | UUID | FK to contacts (nullable) |
| activity_type | VARCHAR(50) | Activity type |
| title | VARCHAR(255) | Activity title |
| notes | TEXT | Details |
| metadata | JSONB | Extra data |
| occurred_at | TIMESTAMPTZ | When it happened |

### contact_activities

Timeline of contact-related activities.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| contact_id | UUID | FK to contacts |
| message_id | UUID | FK to outreach_messages (nullable) |
| activity_type | VARCHAR(50) | Activity type |
| title | VARCHAR(255) | Activity title |
| notes | TEXT | Details |
| metadata | JSONB | Extra data |
| occurred_at | TIMESTAMPTZ | When it happened |

## System Tables

### tasks

User task management for job search workflow.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| title | VARCHAR(255) | Task title |
| description | TEXT | Details |
| type | VARCHAR(50) | Task type |
| status | VARCHAR(50) | pending/in_progress/completed |
| priority | VARCHAR(20) | low/medium/high |
| due_date | TIMESTAMPTZ | Due date |
| company_id | UUID | FK to companies (nullable) |
| job_id | UUID | FK to jobs (nullable) |
| contact_id | UUID | FK to contacts (nullable) |
| source_id | UUID | For dedup + auto-completion |
| completed_at | TIMESTAMPTZ | When completed |

### applications

Platform waitlist/invite system (not job applications).

### api_usage

External API usage tracking (Apollo, Gmail, OpenAI).

### chat_sessions

Agent chat sessions per user.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| title | VARCHAR(255) | Auto-generated from first message |
| status | VARCHAR(20) | active/archived |
| model | VARCHAR(100) | Claude model (locked at creation) |
| ma_agent_id | VARCHAR(100) | Anthropic managed agent ID |
| ma_session_id | VARCHAR(100) | Anthropic managed session ID |
| created_at | TIMESTAMPTZ | Record creation |
| updated_at | TIMESTAMPTZ | Last update |

### agent_runs

Individual agent execution runs within a chat session.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| session_id | UUID | FK to chat_sessions |
| company_id | UUID | FK to companies (nullable) |
| ma_session_id | VARCHAR(100) | Anthropic managed session ID |
| type | VARCHAR(20) | chat/workflow |
| status | VARCHAR(20) | running/review_pending/completed/failed/cancelled/interrupted |
| model | VARCHAR(100) | Claude model used |
| error | TEXT | Error message if failed |
| total_input_tokens | INTEGER | Cumulative input tokens |
| total_output_tokens | INTEGER | Cumulative output tokens |
| total_cost_cents | NUMERIC(10,4) | Cumulative cost |
| tool_call_count | INTEGER | Number of tool calls |
| session_hours | NUMERIC(6,4) | Billable session hours |
| started_at | TIMESTAMPTZ | When run started |
| completed_at | TIMESTAMPTZ | When run finished |

### chat_messages

Messages within a chat session (user, assistant, system).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| session_id | UUID | FK to chat_sessions |
| agent_run_id | UUID | FK to agent_runs (nullable) |
| role | VARCHAR(20) | user/assistant/system |
| content | TEXT | Message content |
| tool_calls | JSONB | Tool calls made by assistant |
| tool_results | JSONB | Tool results returned |
| model | VARCHAR(100) | Model used for this message |
| input_tokens | INTEGER | Tokens consumed |
| output_tokens | INTEGER | Tokens generated |
| cost_cents | NUMERIC(10,4) | Message cost |

### platform_credits

Single-row table for platform-wide Anthropic credit balance.

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Always 1 (CHECK constraint) |
| balance_cents | INTEGER | Current platform balance |
| initial_balance_cents | INTEGER | Starting balance (for reporting) |
| updated_at | TIMESTAMPTZ | Last update |

### scraper_runs

Signal scraper execution metadata.

## Key Relationships

```
companies ──┬── jobs
            ├── contacts
            ├── company_tracking ── users
            ├── company_news
            ├── signals
            └── sequences ── users

jobs ───────┬── job_tracking ── users
            └── job_activities ── users

contacts ───┬── contact_tracking ── users
            │     └── (enrollment via sequence_id FK to sequences)
            ├── contact_activities ── users
            └── outreach_messages ── users
                  └── sequences (nullable)
                  └── outreach_templates (nullable)

interviews ── users + companies + jobs(nullable) + contacts(nullable)
tasks ── users + companies(nullable) + jobs(nullable) + contacts(nullable)

users ──── chat_sessions ── agent_runs
                 └── chat_messages ── agent_runs(nullable)

platform_credits (single-row, no FKs)
```

**Note:** Sequences store steps as JSONB (no separate steps table). Enrollment is tracked directly on contact_tracking (no separate enrollments table).

## Migrations

- Fresh install: `scripts/create_database.sql`
- Upgrades: `scripts/migrations/v{from}_to_v{to}_*.sql`
- Run migrations: `python scripts/run_migrations.py`
- Current schema version: v2.17.0
