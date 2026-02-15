# Database

Schema reference for Melting. Full schema: `scripts/create_database.sql`

## Core Tables

### companies

Global company records (shared across users).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| domain | VARCHAR(255) | Company domain (unique) |
| name | VARCHAR(255) | Company name |
| description | TEXT | Company description |
| industry | VARCHAR(100) | Industry category |
| employee_count | VARCHAR(50) | Size range |
| funding_stage | VARCHAR(50) | Funding stage |
| total_funding | BIGINT | Total funding in cents |
| headquarters | VARCHAR(255) | HQ location |
| founded_year | INTEGER | Year founded |
| logo_url | TEXT | Logo URL |
| linkedin_url | TEXT | LinkedIn URL |
| careers_url | TEXT | Careers page URL |
| apollo_id | VARCHAR(100) | Apollo.io ID |
| enrichment_data | JSONB | Raw Apollo enrichment |
| last_enriched_at | TIMESTAMP | Last enrichment time |
| created_at | TIMESTAMP | Record creation |
| updated_at | TIMESTAMP | Last update |

### jobs

Job listings (global).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| company_id | UUID | FK to companies |
| title | VARCHAR(255) | Job title |
| application_url | TEXT | Apply URL |
| location | VARCHAR(255) | Job location |
| department | VARCHAR(100) | Department |
| seniority | VARCHAR(50) | Level |
| employment_type | VARCHAR(50) | Full-time, etc. |
| remote_policy | VARCHAR(50) | Remote/hybrid/onsite |
| salary_min | INTEGER | Min salary |
| salary_max | INTEGER | Max salary |
| description | TEXT | Full description |
| requirements | JSONB | Requirements list |
| skills | JSONB | Skills list |
| is_active | BOOLEAN | Still open |
| discovered_at | TIMESTAMP | When found |
| last_seen_at | TIMESTAMP | Last verified |

### contacts

People at companies (global).

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| company_id | UUID | FK to companies |
| apollo_id | VARCHAR(100) | Apollo.io ID |
| first_name | VARCHAR(100) | First name |
| last_name | VARCHAR(100) | Last name |
| email | VARCHAR(255) | Email address |
| title | VARCHAR(255) | Job title |
| linkedin_url | TEXT | LinkedIn URL |
| phone | VARCHAR(50) | Phone number |
| seniority | VARCHAR(50) | Level |
| department | VARCHAR(100) | Department |
| enrichment_data | JSONB | Raw Apollo data |

## User Tracking Tables

### user_tracked_companies

User's tracked companies.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| company_id | UUID | FK to companies |
| interest_level | VARCHAR(50) | interested/priority/paused/not_interested |
| notes | TEXT | User notes |
| created_at | TIMESTAMP | When tracked |

### user_tracked_jobs

User's tracked jobs.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| job_id | UUID | FK to jobs |
| status | VARCHAR(50) | saved/applied/interviewing/offer/rejected/withdrawn |
| notes | TEXT | User notes |
| applied_at | TIMESTAMP | When applied |
| created_at | TIMESTAMP | When tracked |

### user_tracked_contacts

User's tracked contacts.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| contact_id | UUID | FK to contacts |
| temperature | VARCHAR(20) | cold/warm/hot |
| how_we_met | TEXT | How they met |
| notes | TEXT | User notes |
| tags | JSONB | Tags list |
| is_starred | BOOLEAN | Starred |
| can_refer_me | BOOLEAN | Can refer |
| created_at | TIMESTAMP | When tracked |

## Outreach Tables

### outreach_templates

Email templates.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| name | VARCHAR(255) | Template name |
| subject | TEXT | Subject line |
| body | TEXT | Body with {{variables}} |
| channel | VARCHAR(20) | email/linkedin |
| category | VARCHAR(50) | initial/follow_up/final/custom |

### outreach_sequences

Outreach campaigns.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| company_id | UUID | FK to companies |
| name | VARCHAR(255) | Sequence name |
| status | VARCHAR(20) | draft/active/paused |

### outreach_messages

Sent/draft messages.

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| user_id | UUID | FK to users |
| contact_id | UUID | FK to contacts |
| subject | TEXT | Subject |
| body | TEXT | Body |
| status | VARCHAR(20) | draft/pending/sent/failed |
| gmail_message_id | VARCHAR(100) | Gmail ID |
| gmail_thread_id | VARCHAR(100) | Thread ID |
| sent_at | TIMESTAMP | When sent |

## Key Relationships

```
companies ──┬── jobs
            ├── contacts
            └── user_tracked_companies ── users

jobs ───────── user_tracked_jobs ── users

contacts ───── user_tracked_contacts ── users
            └── outreach_messages ── users

sequences ──── sequence_steps ── outreach_templates
            └── sequence_enrollments ── contacts
```

## Migrations

- Fresh install: `scripts/create_database.sql`
- Upgrades: `scripts/migrations/v{from}_to_v{to}_*.sql`
- Run migrations: `python scripts/run_migrations.py`
