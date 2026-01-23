# Melting V2 Schema Design

This document defines the database schema for Melting V2, table by table.

---

## Design Principles

### Consistent Entity Scoping Pattern

All three core entities follow the same pattern: **global entity + user tracking junction table**.

```
┌─────────────────────────────────────────────────────────────────┐
│                     GLOBAL ENTITIES                              │
│  (Objective data - same for all users)                          │
├─────────────────────────────────────────────────────────────────┤
│  companies        │  jobs              │  contacts              │
│  - name           │  - title           │  - name                │
│  - domain         │  - location        │  - email               │
│  - enrichment     │  - salary          │  - title               │
│  - research       │  - enrichment      │  - enrichment          │
└─────────────────────────────────────────────────────────────────┘
                              ↕
              USER TRACKING TABLES (Junction)
              (Subjective data - per user)
┌─────────────────────────────────────────────────────────────────┐
│  company_tracking │  job_tracking      │  contact_tracking      │
│  - interest_level │  - status          │  - status              │
│  - notes          │  - applied_at      │  - temperature         │
│                   │  - notes           │  - is_enrolled         │
│                   │  - offer           │  - notes, tags         │
└─────────────────────────────────────────────────────────────────┘
```

**Why this pattern?**

1. **Consistency** - Same mental model for all entities
2. **Data efficiency** - One Apollo enrichment benefits all users
3. **Clear separation** - Entity identity (objective) vs user relationship (subjective)
4. **Query flexibility** - Easy to find "all contacts at company X" or "all users tracking job Y"

**Key insight**: A contact's *identity* (name, email, title) is objective. A user's *relationship* with that contact (notes, tags, sequence status) is subjective. Same logic applies to companies and jobs.

---

## Table: `users`

### Design Decisions

1. **Drop `username`** - Use email as the sole identifier
2. **Consolidate resume fields** - All resume data in single `resume` JSONB
3. **Merge `preferences` + `ai_profile`** - Single `profile` JSONB containing both user-stated preferences and LLM-generated profile data
4. **Consolidate Gmail OAuth** - All Gmail fields in single `gmail` JSONB
5. **Drop `jobs_enriched`** - Compute from `api_usage` table on-demand (or drop entirely)
6. **Drop `notification_prefs`** - Add back when we need Slack/phone notifications
7. **Drop `resume_file_url`** - Legacy S3 field no longer used

### Schema

```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,

    -- Account status
    is_active BOOLEAN DEFAULT TRUE,
    is_admin BOOLEAN DEFAULT FALSE,
    must_change_password BOOLEAN DEFAULT FALSE,
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMPTZ,

    -- User info
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    linkedin_url TEXT,
    github_username VARCHAR(255),
    phone_number VARCHAR(50),

    -- Resume (consolidated)
    resume JSONB DEFAULT NULL,

    -- Profile (merged preferences + ai_profile)
    profile JSONB DEFAULT NULL,

    -- Gmail OAuth (consolidated)
    gmail JSONB DEFAULT NULL,

    -- Invite flow
    temp_password_expires_at TIMESTAMPTZ,

    -- Password reset
    password_reset_token_hash VARCHAR(64),
    password_reset_token_expires_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    last_login TIMESTAMPTZ
);
```

### JSONB Structures

#### `resume` JSONB

```json
{
    "text": "Extracted text content for AI features...",
    "gcs_key": "users/{user_id}/resume_{uuid}.pdf",
    "gcs_bucket": "melting-io-user-data",
    "file_name": "John_Doe_Resume.pdf",
    "size_bytes": 125000,
    "uploaded_at": "2025-01-08T12:00:00Z"
}
```

#### `profile` JSONB

Merged from old `preferences` and `ai_profile`. Single source of truth for user profile.

```json
{
    // === Identity (LLM-extracted from resume) ===
    "summary": "Professional narrative, 2-3 paragraphs...",
    "function": "engineering",
    "secondary_functions": ["product", "data"],
    "seniority": "senior",
    "current_title": "Senior Software Engineer",
    "years_experience": 8,
    "years_in_function": 6,
    "industries": ["fintech", "developer_tools"],

    // === Skills (LLM-extracted, user-editable) ===
    "skills": [
        {
            "name": "Python",
            "proficiency": "expert",
            "years": 6,
            "description": "Built distributed systems at Stripe..."
        }
    ],

    // === Goals (user-defined) ===
    "goals": [
        {
            "goal": "Transition to engineering manager",
            "timeframe": "mid_term",
            "description": "Want to lead a team of 5-8 engineers"
        }
    ],

    // === Values (user-defined) ===
    "values": [
        {
            "value": "Autonomy",
            "description": "Need ownership over technical decisions"
        }
    ],

    // === Passions (user-defined) ===
    "passions": [
        {
            "topic": "AI Agents",
            "description": "Building agentic systems with Claude Code..."
        }
    ],

    // === Job Search Preferences (user-stated) ===
    "target_titles": ["Staff Engineer", "Engineering Manager"],
    "min_salary": 200000,
    "remote_preference": "remote",
    "locations": ["San Francisco", "New York"],
    "preferred_stages": ["series_a", "series_b"],
    "preferred_sizes": ["11-50", "51-200"],
    "preferred_industries": ["developer_tools", "ai"],

    // === Email Preferences ===
    "email_tone": "professional",
    "email_signature": "Best,\nJohn",

    // === Metadata ===
    "generated_at": "2025-01-08T12:00:00Z",
    "last_edited_at": "2025-01-09T14:30:00Z"
}
```

#### `gmail` JSONB

```json
{
    "email": "user@gmail.com",
    "access_token_encrypted": "base64_encrypted_token...",
    "refresh_token_encrypted": "base64_encrypted_token...",
    "token_expires_at": "2025-01-08T13:00:00Z",
    "connected_at": "2025-01-01T10:00:00Z"
}
```

### Indexes

```sql
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_active ON users(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_users_profile_function ON users ((profile->>'function'));
CREATE INDEX idx_users_password_reset_token ON users(password_reset_token_hash)
    WHERE password_reset_token_hash IS NOT NULL;
```

### Fields Removed from V1

| Field | Reason |
|-------|--------|
| `username` | Use email as identifier |
| `resume_text` | Moved to `resume` JSONB |
| `resume_gcs_key` | Moved to `resume` JSONB |
| `resume_gcs_bucket` | Moved to `resume` JSONB |
| `resume_size_bytes` | Moved to `resume` JSONB |
| `resume_file_name` | Moved to `resume` JSONB |
| `resume_uploaded_at` | Moved to `resume` JSONB |
| `resume_file_url` | Legacy S3, no longer used |
| `preferences` | Merged into `profile` JSONB |
| `ai_profile` | Merged into `profile` JSONB |
| `gmail_access_token_encrypted` | Moved to `gmail` JSONB |
| `gmail_refresh_token_encrypted` | Moved to `gmail` JSONB |
| `gmail_token_expires_at` | Moved to `gmail` JSONB |
| `gmail_email` | Moved to `gmail` JSONB |
| `gmail_connected_at` | Moved to `gmail` JSONB |
| `jobs_enriched` | Compute from api_usage or drop |
| `notification_prefs` | Add back when needed |

---

## Table: `companies`

### Design Decisions

1. **Drop `logo_s3_key`** - Unused, only `logo_url` is used (from Apollo)
2. **Consolidate Apollo enrichment** - Individual fields (`revenue`, `funding_stage`, etc.) → `enrichment` JSONB
3. **Simplify concurrency control** - Drop `scrape_started_at`, use `status + updated_at` timeout instead
4. **Keep status fields as columns** - For queryability and indexing
5. **Separate enrichment types** - Apollo, research, and news are different concerns, keep separated
6. **Rename for clarity** - Shorter, consistent naming

### Schema

```sql
CREATE TABLE companies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    domain VARCHAR(255),
    website TEXT,
    career_page_url TEXT,
    logo_url TEXT,

    -- Basic info
    description TEXT,
    industry VARCHAR(100),
    company_size VARCHAR(50),
    location VARCHAR(255),

    -- Job board detection
    job_board_url VARCHAR(500),  -- ATS URL (e.g., jobs.ashbyhq.com/company)

    -- Jobs discovery status (scraping all jobs at company)
    jobs_scrape_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    jobs_scrape_error TEXT,
    last_jobs_scrape_at TIMESTAMPTZ,

    -- Contact discovery status
    contact_search_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    contact_search_error TEXT,
    last_contact_search_at TIMESTAMPTZ,

    -- Apollo enrichment
    apollo_id VARCHAR(255),
    enrichment JSONB,  -- { revenue, funding_stage, funding_total, phone, technologies }
    enriched_at TIMESTAMPTZ,

    -- Research report (Claude web search)
    research_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    research_report JSONB,
    research_generated_at TIMESTAMPTZ,

    -- News discovery
    news_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    news_error TEXT,
    blog_url TEXT,
    news_updated_at TIMESTAMPTZ,

    -- Signals (funding, hiring, news events)
    signals JSONB,            -- { funding: {...}, hiring: {...}, news: [...] }
    signals_updated_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

### JSONB Structures

#### `enrichment` JSONB (Apollo data)

```json
{
    "revenue": 50000000,
    "funding_stage": "series_b",
    "funding_total": 25000000,
    "phone": "+1-555-123-4567",
    "technologies": ["python", "react", "postgresql", "aws"],
    "employee_count": 150
}
```

#### `research_report` JSONB

Generated by Claude web search. Comprehensive company research report.

```json
{
    "executive_summary": "2-3 sentence company overview...",
    "key_facts": {
        "founded": "2020",
        "headquarters": "San Francisco, CA",
        "team_size": "50-100",
        "funding_total": "$50M",
        "funding_stage": "Series B",
        "key_customers": ["Customer A", "Customer B"],
        "industry": "Developer Tools"
    },
    "leadership": "Markdown content about founders and key executives...",
    "products_technology": "Markdown content about products, tech stack, differentiators...",
    "funding_investors": "Markdown content about funding rounds, investors...",
    "customers_use_cases": "Markdown content about customers, case studies...",
    "market_competition": "Markdown content about competitors, positioning...",
    "culture": "Markdown content about values, work environment...",
    "strategic_outlook": "Markdown content about growth strategy, challenges...",
    "sources": ["https://...", "https://..."]
}
```

**Note:** `key_facts` may overlap with Apollo `enrichment` data. Apollo is the source of truth for firmographics; research report provides narrative context and web-sourced insights.

#### `signals` JSONB

Real-time intelligence about company activity (funding, hiring). Updated by sourcing pipeline.

```json
{
    "funding": {
        "amount": "$15M",
        "round": "Series A",
        "date": "2025-01-05",
        "source": "startups.gallery",
        "investors": ["a16z", "Sequoia"]
    },
    "hiring": {
        "open_roles_count": 12,
        "engineering_roles": 8,
        "growth_signal": "high",
        "last_checked": "2025-01-09"
    }
}
```

**Signal types:**
- `funding` - Recent funding round (from sourcing sources like startups.gallery)
- `hiring` - Job posting growth/velocity (derived from job discovery)

**Note:** News articles are stored in the separate `company_news` table for better queryability, indexing, and deduplication.

**Query examples:**
```sql
-- Companies that raised funding in last 30 days
SELECT * FROM companies
WHERE signals->'funding'->>'date' >= (NOW() - INTERVAL '30 days')::text;

-- Companies with high hiring signal
SELECT * FROM companies
WHERE signals->'hiring'->>'growth_signal' = 'high';
```

---

## Table: `company_news`

### Design Decisions

1. **Separate table instead of JSONB** - News articles are stored in their own table rather than `signals.news` JSONB for:
   - Better queryability (filter by date, search headlines)
   - Proper indexing
   - Natural deduplication via unique constraint
   - Independent TLDR generation tracking

2. **Claude-generated TLDRs** - Each article can have an AI-generated summary stored in `tldr` field

3. **Published vs discovered dates** - Track both when the article was published and when we discovered it

### Schema

```sql
CREATE TABLE company_news (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    article_url TEXT NOT NULL,
    headline TEXT,
    tldr TEXT,                    -- Claude-generated summary
    published_date DATE,          -- When article was published
    discovered_at TIMESTAMPTZ DEFAULT NOW(),
    generated_at TIMESTAMPTZ,     -- When TLDR was generated

    UNIQUE(company_id, article_url)
);
```

### Indexes

```sql
CREATE INDEX idx_company_news_company ON company_news(company_id);
CREATE INDEX idx_company_news_date ON company_news(published_date DESC);
```

### Query Patterns

```sql
-- Get recent news for a company
SELECT * FROM company_news
WHERE company_id = $1
ORDER BY published_date DESC NULLS LAST, discovered_at DESC
LIMIT 10;

-- Get articles without TLDRs (for batch processing)
SELECT * FROM company_news
WHERE tldr IS NULL
ORDER BY discovered_at DESC;
```

### Indexes

```sql
CREATE INDEX idx_companies_name ON companies(name);
CREATE INDEX idx_companies_domain ON companies(domain);
CREATE INDEX idx_companies_apollo_id ON companies(apollo_id);
CREATE INDEX idx_companies_jobs_scrape_status ON companies(jobs_scrape_status);
CREATE INDEX idx_companies_contact_search_status ON companies(contact_search_status)
    WHERE contact_search_status IS NOT NULL;
```

### Concurrency Control

Instead of `scrape_started_at`, use status + timeout:

```sql
-- Find companies safe to scrape (not currently processing, or stale processing)
WHERE jobs_scrape_status != 'processing'
   OR updated_at < NOW() - INTERVAL '10 minutes'
```

### Fields Removed from V1

| Field | Reason |
|-------|--------|
| `logo_s3_key` | Unused - only `logo_url` is used |
| `scrape_started_at` | Use status + updated_at timeout instead |
| `contacts_search_started_at` | Use status + updated_at timeout instead |
| `revenue` | Moved to `enrichment` JSONB |
| `funding_stage` | Moved to `enrichment` JSONB |
| `funding_total` | Moved to `enrichment` JSONB |
| `phone` | Moved to `enrichment` JSONB |
| `technologies` | Moved to `enrichment` JSONB |
| `news_requested_by_user_id` | Track in api_usage if needed |
| `apollo_organization_id` | Renamed to `apollo_id` |
| `research_report_generated_at` | Renamed to `research_generated_at` |
| `news_last_updated_at` | Renamed to `news_updated_at` |

---

## Table: `contacts`

### Design Decisions

1. **Global contacts** - Contacts belong to companies, not users. Same pattern as `jobs`. A contact's *identity* (name, email, title) is objective; a user's *relationship* with that contact is subjective.
2. **Consistent scoping pattern** - All three core entities follow the same pattern:
   - `companies` (global) ↔ `company_tracking` (user relationship)
   - `jobs` (global) ↔ `job_tracking` (user relationship)
   - `contacts` (global) ↔ `contact_tracking` (user relationship)
3. **Shared enrichment** - One Apollo lookup benefits all users. No duplicate enrichment costs.
4. **Denormalize role info** - `title`, `department`, `seniority` as columns for query convenience.

### Schema

```sql
CREATE TABLE contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Core identity
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    email VARCHAR(255),
    linkedin_url TEXT,

    -- Role info (denormalized from enrichment for query convenience)
    title VARCHAR(255),
    department VARCHAR(100),  -- engineering, sales, hr, etc.
    seniority VARCHAR(50),    -- senior, manager, director, vp, c_suite

    -- Enrichment (Apollo data)
    apollo_id VARCHAR(255),
    enrichment JSONB,         -- Full Apollo response
    enriched_at TIMESTAMPTZ,

    -- Source tracking
    source VARCHAR(50),       -- 'apollo', 'linkedin', 'manual', 'import'
    discovered_at TIMESTAMPTZ DEFAULT NOW(),

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Prevent duplicate contacts: same company + email
    CONSTRAINT unique_contact_per_company UNIQUE (company_id, email)
);
```

### Indexes

```sql
CREATE INDEX idx_contacts_company_id ON contacts(company_id);
CREATE INDEX idx_contacts_email ON contacts(email) WHERE email IS NOT NULL;
CREATE INDEX idx_contacts_linkedin ON contacts(linkedin_url) WHERE linkedin_url IS NOT NULL;
CREATE INDEX idx_contacts_apollo_id ON contacts(apollo_id) WHERE apollo_id IS NOT NULL;
CREATE INDEX idx_contacts_seniority ON contacts(seniority) WHERE seniority IS NOT NULL;
CREATE INDEX idx_contacts_department ON contacts(department) WHERE department IS NOT NULL;
```

### Fields Removed from V1

| Field | Reason |
|-------|--------|
| `user_id` | Contacts are now global; user relationship in `contact_tracking` |
| `notes` | Moved to `contact_tracking` |
| `tags` | Moved to `contact_tracking` |
| `how_we_met` | Moved to `contact_tracking` |
| `can_refer_me` | Moved to `contact_tracking` |
| `is_starred` | Moved to `contact_tracking` |
| `is_enrolled` | Moved to `contact_tracking` |
| `is_engaged` | Moved to `contact_tracking` |

### Tables Deleted

| Table | Reason |
|-------|--------|
| `contact_enrichments` | Enrichment now lives directly on global `contacts` table |

---

## Table: `jobs`

### Design Decisions

1. **Global jobs** - Jobs belong to companies, not users. Scrape once, all users see jobs. User-specific data (tracking, notes) goes in `job_tracking`.
2. **Enrichment in JSONB** - Rich job details (description, requirements, benefits, tech stack) stored in `enrichment` JSONB.
3. **Denormalized filter fields** - `title`, `location`, `department`, `seniority`, `remote_policy`, `salary_*` as columns for fast filtering/indexing.
4. **Both dates** - `posted_at` (when company posted, if obtainable) and `discovered_at` (when we found it).
5. **Simplified enrichment tracking** - Drop `enrichment_started_at` and `enrichment_requested_by`, use status + updated_at timeout.

### Schema

```sql
CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Core job data (for display + filtering)
    title VARCHAR(500) NOT NULL,
    location VARCHAR(255),
    department VARCHAR(100),      -- engineering, sales, marketing (optional, if obtainable)
    seniority VARCHAR(50),        -- junior, mid, senior, staff, principal, director, vp
    employment_type VARCHAR(50),  -- full_time, part_time, contract, intern
    remote_policy VARCHAR(50),    -- remote, hybrid, onsite

    -- Salary (denormalized for filtering)
    salary_min INTEGER,
    salary_max INTEGER,
    salary_currency VARCHAR(3) DEFAULT 'USD',

    -- Application
    application_url TEXT NOT NULL,

    -- Enriched job details (LLM-extracted from job page)
    enrichment JSONB,               -- { description, requirements, benefits, tech_stack, ... }
    enrichment_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    enrichment_error TEXT,
    enriched_at TIMESTAMPTZ,

    -- Scraper metadata
    source VARCHAR(50),           -- greenhouse, lever, ashby, yc, dover, career_page
    external_id VARCHAR(255),     -- job ID from source platform

    -- Job lifecycle
    is_active BOOLEAN DEFAULT TRUE,
    deactivated_at TIMESTAMPTZ,

    -- Dates
    posted_at TIMESTAMPTZ,                    -- when company posted (if obtainable, nullable)
    discovered_at TIMESTAMPTZ DEFAULT NOW(),  -- when we found it

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Prevent duplicate jobs
    CONSTRAINT unique_job_per_company UNIQUE (company_id, application_url)
);
```

### `enrichment` JSONB Structure

```json
{
    "description": "Full job description text...",
    "requirements": ["5+ years Python", "AWS experience", "CS degree preferred"],
    "benefits": ["Health insurance", "401k match", "Unlimited PTO"],
    "tech_stack": ["Python", "React", "PostgreSQL", "AWS"],
    "visa_sponsorship": true,
    "equity": "0.1% - 0.5%",
    "team_size": 8,
    "reports_to": "VP of Engineering"
}
```

### Indexes

```sql
CREATE INDEX idx_jobs_company_id ON jobs(company_id);
CREATE INDEX idx_jobs_is_active ON jobs(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_jobs_discovered_at ON jobs(discovered_at);
CREATE INDEX idx_jobs_source ON jobs(source);

-- Filtering indexes
CREATE INDEX idx_jobs_department ON jobs(department) WHERE department IS NOT NULL;
CREATE INDEX idx_jobs_seniority ON jobs(seniority) WHERE seniority IS NOT NULL;
CREATE INDEX idx_jobs_remote_policy ON jobs(remote_policy) WHERE remote_policy IS NOT NULL;
```

### Fields Removed from V1

| Field | Reason |
|-------|--------|
| `raw_html_temp` | No S3 migration |
| `markdown_temp` | No S3 migration |
| `raw_html_s3_key` | No S3 migration |
| `markdown_s3_key` | No S3 migration |
| `description` | Moved to `enrichment` JSONB |
| `requirements` | Moved to `enrichment` JSONB |
| `benefits` | Moved to `enrichment` JSONB |
| `job_details` | Renamed to `enrichment` |
| `job_details_scraped_at` | Renamed to `enriched_at` |
| `enrichment_started_at` | Use status + updated_at timeout |
| `enrichment_requested_by` | Track in api_usage if needed |
| `scraper_metadata` | Debugging cruft |
| `raw_data` | Debugging cruft |
| `role_type` | Redundant with `department` |
| `scraped_at` | Renamed to `discovered_at` |
| `posted_date` | Renamed to `posted_at` (TIMESTAMPTZ) |

---

## Table: `company_tracking`

### Design Decisions

1. **Lightweight user interest** - Tracks user's interest in a company, not derived status
2. **No auto-computed status** - Status like "interviewing" or "has_offer" is derived from `job_tracking`, not stored here
3. **User-controlled interest level** - User sets their own interest level, independent of application status

### Schema

```sql
CREATE TABLE company_tracking (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- User's subjective assessment
    interest_level VARCHAR(20) DEFAULT 'interested',  -- interested, priority, paused, not_interested

    -- User notes about the company
    notes TEXT,

    -- Timestamps
    tracked_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (user_id, company_id)
);
```

### Interest Level Values

| Level | Description |
|-------|-------------|
| `interested` | Default - user is tracking the company |
| `priority` | High priority target company |
| `paused` | Temporarily not pursuing |
| `not_interested` | No longer interested (soft delete) |

### Indexes

```sql
CREATE INDEX idx_company_tracking_user_id ON company_tracking(user_id);
CREATE INDEX idx_company_tracking_company_id ON company_tracking(company_id);
CREATE INDEX idx_company_tracking_interest ON company_tracking(user_id, interest_level);
```

### Key Design Decision: No Derived Status

Company status (e.g., "interviewing", "has offer") is **not stored** - it's derived from `job_tracking` at query time:

```sql
-- Example: Get company status with derived job info
SELECT
    ct.company_id,
    ct.interest_level,
    ct.notes,
    MAX(CASE WHEN jt.status = 'offer' THEN 1 ELSE 0 END) as has_offer,
    COUNT(jt.job_id) FILTER (WHERE jt.status = 'interviewing') as interviewing_count,
    COUNT(jt.job_id) FILTER (WHERE jt.status IN ('saved', 'applied', 'interviewing')) as active_jobs
FROM company_tracking ct
LEFT JOIN job_tracking jt ON ct.company_id = (
    SELECT j.company_id FROM jobs j WHERE j.id = jt.job_id
) AND ct.user_id = jt.user_id
GROUP BY ct.company_id, ct.interest_level, ct.notes;
```

This avoids sync issues between company status and job status.

### Fields Removed from V1 (`user_companies`)

| Field | Reason |
|-------|--------|
| `status` | Removed - derive from job_tracking instead |
| `interested_job_ids` | Removed - query from job_tracking instead |
| `priority` | Replaced with `interest_level` |
| `outreach_started_at` | Removed - derive from contact_tracking |
| `in_conversation_at` | Removed - derive from contact_tracking |
| `interviewing_at` | Removed - derive from job_tracking |
| `closed_at` | Removed - derive from job_tracking |

### Renamed

| Old Name | New Name |
|----------|----------|
| `user_companies` | `company_tracking` |

---

## Table: `job_tracking`

### Design Decisions

1. **Consistent naming** - `job_tracking` follows the pattern: `company_tracking`, `job_tracking`, `contact_tracking`
2. **Junction table pattern** - Jobs are global entities; this tracks user's relationship to jobs
3. **Pipeline stages** - Status values represent job application funnel stages
4. **Offer as JSONB** - Flexible structure for offer details (salary, equity, deadline, etc.)
5. **Drop unused fields** - Remove `priority` (not used), move `rejection_reason` to activities

### Schema

```sql
CREATE TABLE job_tracking (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- Pipeline status
    status VARCHAR(50) DEFAULT 'saved',  -- saved, applied, interviewing, offer, rejected, withdrawn

    -- Key dates
    applied_at TIMESTAMPTZ,
    interview_date TIMESTAMPTZ,

    -- User notes
    notes TEXT,

    -- Offer details (when status = 'offer')
    offer JSONB,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (user_id, job_id)
);
```

### Status Values

| Status | Description |
|--------|-------------|
| `saved` | User saved/bookmarked the job, hasn't applied yet |
| `applied` | Application submitted |
| `interviewing` | In interview process |
| `offer` | Received an offer |
| `rejected` | Application rejected by company |
| `withdrawn` | User withdrew from process |

### `offer` JSONB Structure

```json
{
    "salary": 180000,
    "equity": "0.1%",
    "bonus": 20000,
    "start_date": "2025-03-01",
    "deadline": "2025-02-15",
    "notes": "Negotiating remote work..."
}
```

### Indexes

```sql
CREATE INDEX idx_job_tracking_user_id ON job_tracking(user_id);
CREATE INDEX idx_job_tracking_job_id ON job_tracking(job_id);
CREATE INDEX idx_job_tracking_status ON job_tracking(user_id, status);
CREATE INDEX idx_job_tracking_applied ON job_tracking(user_id, applied_at)
    WHERE applied_at IS NOT NULL;
```

### Fields Removed from V1 (`user_jobs`)

| Field | Reason |
|-------|--------|
| `priority` | Not used in practice |
| `rejection_reason` | Move to `job_activities` as an activity event |
| `offer_details` | Renamed to `offer` |

### Renamed

| Old Name | New Name |
|----------|----------|
| `user_jobs` | `job_tracking` |

---

## Table: `sequences`

### Design Decisions

1. **One sequence per user+company** - A sequence defines the outreach template for a user's pursuit of a company
2. **Steps in JSONB** - Flexible step definitions without separate table
3. **Enrollment state on contact_tracking** - The `sequence_enrollments` table is DELETED; enrollment state lives on `contact_tracking` because it represents "user's relationship with contact"

### Schema

```sql
CREATE TABLE sequences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Sequence definition
    name VARCHAR(255) DEFAULT 'Outreach Sequence',
    status VARCHAR(20) DEFAULT 'draft',  -- draft, active, paused, completed

    -- Steps definition (flexible JSONB)
    steps JSONB NOT NULL DEFAULT '[]',

    -- Completion settings
    final_response_window_days INT DEFAULT 7,  -- Days to wait after last step for response

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- One sequence per user+company
    UNIQUE(user_id, company_id)
);
```

### `steps` JSONB Structure

**Default: 3 steps (1 cold outreach + 2 follow-ups)**

```json
[
    {
        "step_number": 1,
        "delay_days": 0,
        "template_id": "uuid-of-cold-outreach-template",
        "subject_override": null,
        "description": "Initial cold outreach"
    },
    {
        "step_number": 2,
        "delay_days": 3,
        "template_id": "uuid-of-follow-up-1-template",
        "subject_override": "Re: {{original_subject}}",
        "description": "First follow-up (3 days after step 1)"
    },
    {
        "step_number": 3,
        "delay_days": 7,
        "template_id": "uuid-of-follow-up-2-template",
        "subject_override": "Re: {{original_subject}}",
        "description": "Final follow-up (7 days after step 2)"
    }
]
```

**Step Fields:**
| Field | Type | Description |
|-------|------|-------------|
| `step_number` | int | 1-indexed step position |
| `delay_days` | int | Days to wait after previous step before generating draft |
| `template_id` | uuid | Template to use for draft generation |
| `subject_override` | string | Optional subject (use `{{original_subject}}` for reply threading) |
| `description` | string | Human-readable step description |

**Timing Example:**
```
Day 0:  Step 1 draft created immediately on enrollment
Day 0:  User reviews and sends cold outreach
Day 3:  Step 2 draft auto-generated (if no response)
Day 3:  User reviews and sends follow-up 1
Day 10: Step 3 draft auto-generated (if no response)
Day 10: User reviews and sends follow-up 2
Day 17: Sequence exhausted (final_response_window_days after step 3)
```

### Status Values

| Status | Description |
|--------|-------------|
| `draft` | Sequence created but not started |
| `active` | Sequence is running, contacts enrolled |
| `paused` | Temporarily stopped |
| `completed` | All enrolled contacts have finished or been removed |

### Indexes

```sql
CREATE INDEX idx_sequences_user_id ON sequences(user_id);
CREATE INDEX idx_sequences_company_id ON sequences(company_id);
CREATE INDEX idx_sequences_status ON sequences(user_id, status);
```

### Tables Deleted

| Table | Reason |
|-------|--------|
| `sequence_enrollments` | Merged into `contact_tracking` - enrollment state is user's relationship with contact |
| `sequence_steps` | Merged into `sequences.steps` JSONB |

---

## Table: `contact_tracking`

### Design Decisions

1. **Junction table pattern** - Same as `job_tracking`. Tracks user's relationship with a contact.
2. **Sequence enrollment state here** - Enrollment represents "user's relationship with this contact", not a separate entity.
3. **Single unified status field** - Combines lifecycle and enrollment state into one field. No sync logic needed.
4. **Generated `is_enrolled` column** - Computed automatically by PostgreSQL, no drift possible.
5. **No `temperature` field** - Derive warmth from status (engaged/converted = warm/hot).

### Schema

```sql
CREATE TABLE contact_tracking (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- Unified status (lifecycle + enrollment state combined)
    -- Enrollment states: draft_pending, awaiting_response, paused
    -- Terminal states: contacted, engaged, exhausted, converted, bounced
    status VARCHAR(50) DEFAULT 'identified',

    -- Generated column: TRUE when actively in a sequence
    is_enrolled BOOLEAN GENERATED ALWAYS AS (
        status IN ('draft_pending', 'awaiting_response', 'paused')
    ) STORED,

    -- User bookmark
    is_starred BOOLEAN DEFAULT FALSE,

    -- User's relationship data
    notes TEXT,
    tags TEXT[],              -- ['referral', 'warm-intro', 'met-at-conference']
    how_we_met TEXT,
    can_refer_me BOOLEAN DEFAULT FALSE,

    -- === SEQUENCE STATE (only relevant when is_enrolled = true) ===
    sequence_id UUID REFERENCES sequences(id) ON DELETE SET NULL,
    current_step INT DEFAULT 0,
    next_step_at TIMESTAMPTZ,
    last_sent_at TIMESTAMPTZ,
    draft_message_id UUID REFERENCES outreach_messages(id) ON DELETE SET NULL,
    original_subject TEXT,          -- For threading follow-ups
    error_message TEXT,
    error_count INT DEFAULT 0,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (user_id, contact_id)
);
```

### Status Values (Unified)

The `status` field combines lifecycle state and enrollment state into a single field:

| Status | Description | is_enrolled |
|--------|-------------|-------------|
| `identified` | User added contact to their list, no outreach yet | FALSE |
| `draft_pending` | Enrolled in sequence, draft awaiting user approval | TRUE |
| `awaiting_response` | Message sent, waiting for reply or next step | TRUE |
| `paused` | User paused this contact's sequence | TRUE |
| `contacted` | Exited sequence (unenrolled or exhausted), no response | FALSE |
| `engaged` | Contact responded - active conversation | FALSE |
| `exhausted` | Sequence completed with no response | FALSE |
| `converted` | Successful outcome (intro, referral, meeting) | FALSE |
| `bounced` | Email bounced (terminal, requires manual fix) | FALSE |

**Status Transitions:**
```
identified
    ↓ enroll_contact()
draft_pending
    ↓ send_draft()
awaiting_response
    ├── contact responds → engaged → converted
    ├── next step ready (background task) → draft_pending
    ├── final step + wait period done → exhausted
    ├── user pauses → paused → (resume) → draft_pending
    ├── user unenrolls → contacted
    └── email bounces → bounced

contacted (can re-enroll)
    ↓ enroll_contact()
draft_pending ...

exhausted (can resurrect)
    ↓ resurrect_contact()
draft_pending ...
```

### Deriving Temperature from Status

Temperature (relationship warmth) is **derived**, not stored:

| Status | Derived Temperature |
|--------|---------------------|
| `identified`, `draft_pending`, `awaiting_response`, `paused`, `contacted`, `exhausted`, `bounced` | cold |
| `engaged` | warm |
| `converted` | hot |

```python
def get_temperature(status: str) -> str:
    if status == "converted":
        return "hot"
    if status == "engaged":
        return "warm"
    return "cold"
```

**Note:** If you need manual temperature override (e.g., "I know this person from a conference"), add a nullable `temperature_override` column that takes precedence when set.

### Indexes

```sql
CREATE INDEX idx_contact_tracking_user_id ON contact_tracking(user_id);
CREATE INDEX idx_contact_tracking_contact_id ON contact_tracking(contact_id);
CREATE INDEX idx_contact_tracking_status ON contact_tracking(user_id, status);
CREATE INDEX idx_contact_tracking_sequence_id ON contact_tracking(sequence_id)
    WHERE sequence_id IS NOT NULL;

-- Enrolled contacts (generated column)
CREATE INDEX idx_contact_tracking_enrolled ON contact_tracking(user_id)
    WHERE is_enrolled = TRUE;

-- Starred contacts
CREATE INDEX idx_contact_tracking_starred ON contact_tracking(user_id)
    WHERE is_starred = TRUE;

-- Sequence executor: contacts ready for next step
CREATE INDEX idx_contact_tracking_next_step ON contact_tracking(next_step_at)
    WHERE status = 'awaiting_response' AND next_step_at IS NOT NULL;

-- Pending drafts
CREATE INDEX idx_contact_tracking_drafts ON contact_tracking(user_id)
    WHERE status = 'draft_pending';
```

### Query Patterns

```sql
-- Who can I enroll? (not currently in sequence)
SELECT * FROM contact_tracking
WHERE user_id = $1
  AND NOT is_enrolled;

-- Who's engaged/converted? (warm/hot)
SELECT * FROM contact_tracking
WHERE user_id = $1
  AND status IN ('engaged', 'converted');

-- Who's currently in sequences?
SELECT * FROM contact_tracking
WHERE user_id = $1
  AND is_enrolled = TRUE;

-- Get contacts ready for next step (sequence executor query)
SELECT * FROM contact_tracking
WHERE status = 'awaiting_response'
  AND next_step_at <= NOW();

-- Get contacts awaiting user approval (drafts)
SELECT * FROM contact_tracking
WHERE user_id = $1
  AND status = 'draft_pending';

-- Get enrolled contacts for a specific sequence
SELECT * FROM contact_tracking
WHERE sequence_id = $1
  AND is_enrolled = TRUE;
```

### Fields Changed from V1

| V1 Field | V2 Change | Reason |
|----------|-----------|--------|
| `status` + `enrollment_status` | Merged into single `status` | One source of truth, no sync logic |
| `temperature` | Removed (derived from status) | Simplification - engaged=warm, converted=hot |
| `is_enrolled` | Generated column | Computed by PostgreSQL, no drift |
| `is_engaged` (boolean) | Now `status = 'engaged'` | Part of unified status |
| `user_id` on contacts | Moved to `contact_tracking` | Contacts are now global entities |

---

## Sequence Lifecycle (Complete Flow)

### State Machine (Simplified)

With the unified `status` field, the state machine is cleaner:

```
                                    ┌─────────────────┐
                                    │   IDENTIFIED    │
                                    │ is_enrolled: false
                                    └────────┬────────┘
                                             │
                                      enroll_contact()
                                             │
                                             ▼
                                    ┌─────────────────┐
                                    │  DRAFT_PENDING  │ ◄──────────────────┐
                                    │ is_enrolled: true                    │
                                    │ current_step: N                      │
                                    └────────┬────────┘                    │
                                             │                             │
                         user reviews draft via MCP/UI                     │
                         user calls send_draft()                           │
                                             │                             │
                                             ▼                             │
                                    ┌─────────────────┐                    │
                                    │AWAITING_RESPONSE│                    │
                                    │ is_enrolled: true                    │
                                    │ next_step_at: set                    │
                                    └────────┬────────┘                    │
                                             │                             │
                    ┌────────────────────────┼────────────────────────┐    │
                    │                        │                        │    │
           contact responds         threshold passes           user pauses │
           mark_responded()         (background task)          pause_contact()
                    │                        │                        │    │
                    ▼                        │                        ▼    │
        ┌───────────────────┐               │             ┌───────────────┐
        │      ENGAGED      │               │             │    PAUSED     │
        │ is_enrolled: false│               │             │ is_enrolled:  │
        └────────┬──────────┘               │             │   true        │
                 │                          │             └───────────────┘
        mark_converted()        ┌───────────┴───────────┐
                 │              │                       │
                 ▼         more steps left       final step done
        ┌───────────────┐      │                       │
        │   CONVERTED   │      │                       ▼
        │is_enrolled:false     │             ┌───────────────────┐
        └───────────────┘      │             │     EXHAUSTED     │
                               │             │ is_enrolled: false│
                               │             └───────────────────┘
                               │
                  advance step, generate draft
                               │
                               └─────────────────────────────────────┘
```

### State Transitions Table (Simplified)

| Trigger | From Status | To Status | Other Field Changes |
|---------|-------------|-----------|---------------------|
| `enroll_contact()` | identified | draft_pending | `current_step→1`, `sequence_id→<id>`, create draft |
| `send_draft()` | draft_pending | awaiting_response | `last_sent_at→NOW()`, `next_step_at→NOW()+delay` |
| `mark_responded()` | awaiting_response | engaged | clear sequence fields |
| threshold + more steps | awaiting_response | draft_pending | `current_step→N+1`, create draft |
| threshold + final step | awaiting_response | exhausted | clear sequence fields |
| `pause_contact()` | draft_pending/awaiting_response | paused | - |
| `resume_contact()` | paused | draft_pending | generate draft if needed |
| `unenroll_contact()` | any enrolled | contacted | clear sequence fields |
| `resurrect_contact()` | exhausted | draft_pending | `current_step→1`, `sequence_id→<id>`, create draft |
| `mark_converted()` | engaged | converted | - |
| bounce detected | awaiting_response | bounced | clear sequence fields |

**Note:** "clear sequence fields" means: `sequence_id→NULL`, `current_step→0`, `next_step_at→NULL`, `draft_message_id→NULL`

### MCP Workflow for Draft Review & Send

The MCP server exposes tools for reviewing and sending drafts:

```
USER (via Claude/MCP client)                    MCP SERVER
─────────────────────────                       ──────────

"Show me my pending drafts"
        │
        └──────────────────────────────────────► get_pending_drafts()
                                                Returns: [
                                                  {
                                                    contact_id: "...",
                                                    contact_name: "Jane Smith",
                                                    company: "Stripe",
                                                    step: 1,
                                                    subject: "Quick question about...",
                                                    body: "Hi Jane, I noticed...",
                                                    draft_message_id: "..."
                                                  },
                                                  ...
                                                ]

"Edit the draft for Jane - change greeting to 'Hey Jane'"
        │
        └──────────────────────────────────────► update_draft(
                                                  contact_id="...",
                                                  body="Hey Jane, I noticed..."
                                                )

"Looks good, send it"
        │
        └──────────────────────────────────────► send_draft(contact_id="...")
                                                - Sends via Gmail
                                                - Updates status to 'contacted'
                                                - Advances enrollment state
                                                - Creates activity
                                                Returns: {
                                                  status: "sent",
                                                  message_id: "...",
                                                  next_step_at: "2024-01-15"
                                                }

"Skip the draft for John, not a good fit"
        │
        └──────────────────────────────────────► skip_step(
                                                  contact_id="...",
                                                  reason="Not relevant for this role"
                                                )
```

### Key Business Rules

1. **Draft approval required** - Every draft must be explicitly sent by the user. No auto-sending.

2. **Response exits sequence** - Any response (positive or negative) moves contact to `engaged` status and exits the sequence.

3. **Bounces are terminal** - Bounced emails exit the sequence. User must fix email and manually re-enroll.

4. **Pausing is per-contact** - Individual contacts can be paused without affecting the sequence or other contacts.

5. **Thread continuity** - Follow-up emails use `original_subject` with "Re:" prefix for email threading.

6. **`is_enrolled` is generated** - Never set manually. PostgreSQL computes it from `status IN ('draft_pending', 'awaiting_response', 'paused')`.

---

## Table: `job_activities`

### Design Decisions

1. **Separate from contact_activities** - Job and contact activities have different types and lifecycles
2. **Clean FK to jobs** - No polymorphic references, direct FK to jobs table
3. **Immutable history** - Activities are append-only, never edited
4. **Optional contact link** - Some job activities involve a contact (interviewer, referrer)

### Schema

```sql
CREATE TABLE job_activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- Optional: contact involved in this activity (interviewer, referrer)
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,

    -- Activity data
    activity_type VARCHAR(50) NOT NULL,
    title VARCHAR(255) NOT NULL,
    notes TEXT,
    metadata JSONB,

    -- Timing
    occurred_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Activity Types

| Activity Type | Description | Metadata |
|--------------|-------------|----------|
| `saved` | User saved/bookmarked the job | |
| `applied` | Submitted application | `{method: 'direct'/'referral', referrer_contact_id?}` |
| `phone_screen_scheduled` | Phone screen scheduled | `{datetime, interviewer?}` |
| `phone_screen_completed` | Phone screen done | `{notes, outcome: 'positive'/'neutral'/'negative'}` |
| `interview_scheduled` | Interview scheduled | `{datetime, type: 'technical'/'behavioral'/'onsite', interviewer?}` |
| `interview_completed` | Interview done | `{notes, outcome}` |
| `take_home_assigned` | Take home assignment received | `{due_date, description}` |
| `take_home_submitted` | Take home submitted | |
| `offer_received` | Got an offer | `{salary, equity, bonus, deadline}` |
| `offer_negotiating` | In negotiation | `{notes}` |
| `offer_accepted` | Accepted offer | `{final_salary, start_date}` |
| `offer_declined` | Declined offer | `{reason}` |
| `rejected` | Application rejected | `{stage, reason?}` |
| `withdrawn` | User withdrew | `{reason}` |
| `feedback_received` | Got feedback from company | `{feedback}` |
| `status_changed` | Pipeline status changed | `{from, to}` |
| `note_added` | User added a note | `{note}` |

### Indexes

```sql
CREATE INDEX idx_job_activities_user_id ON job_activities(user_id);
CREATE INDEX idx_job_activities_job_id ON job_activities(job_id);
CREATE INDEX idx_job_activities_user_job ON job_activities(user_id, job_id);
CREATE INDEX idx_job_activities_occurred_at ON job_activities(user_id, occurred_at DESC);
CREATE INDEX idx_job_activities_type ON job_activities(user_id, activity_type);
CREATE INDEX idx_job_activities_contact ON job_activities(contact_id)
    WHERE contact_id IS NOT NULL;
```

### Query Patterns

```sql
-- Get timeline for a job
SELECT * FROM job_activities
WHERE user_id = $1 AND job_id = $2
ORDER BY occurred_at DESC;

-- Get all interviews scheduled this week
SELECT ja.*, j.title as job_title, c.name as company_name
FROM job_activities ja
JOIN jobs j ON ja.job_id = j.id
JOIN companies c ON j.company_id = c.id
WHERE ja.user_id = $1
  AND ja.activity_type IN ('interview_scheduled', 'phone_screen_scheduled')
  AND (ja.metadata->>'datetime')::timestamptz BETWEEN NOW() AND NOW() + INTERVAL '7 days';

-- Get recent activity across all jobs
SELECT * FROM job_activities
WHERE user_id = $1
ORDER BY occurred_at DESC
LIMIT 20;
```

---

## Table: `contact_activities`

### Design Decisions

1. **Separate from job_activities** - Contact activities are outreach-focused
2. **Clean FK to contacts** - Direct FK, no polymorphic references
3. **Message link** - Many contact activities relate to a specific message

### Schema

```sql
CREATE TABLE contact_activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- Optional: message that triggered this activity
    message_id UUID REFERENCES outreach_messages(id) ON DELETE SET NULL,

    -- Activity data
    activity_type VARCHAR(50) NOT NULL,
    title VARCHAR(255) NOT NULL,
    notes TEXT,
    metadata JSONB,

    -- Timing
    occurred_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Activity Types

| Activity Type | Description | Metadata |
|--------------|-------------|----------|
| `identified` | Added contact to tracking | `{source: 'apollo'/'linkedin'/'manual'}` |
| `enrolled` | Enrolled in sequence | `{sequence_id}` |
| `email_drafted` | Draft generated | `{step, message_id}` |
| `email_sent` | Email sent | `{step, message_id, subject}` |
| `email_opened` | Email opened (if tracked) | `{message_id, opened_at}` |
| `email_clicked` | Link clicked (if tracked) | `{message_id, link}` |
| `email_bounced` | Email bounced | `{message_id, reason}` |
| `responded` | Contact replied | `{message_id, sentiment: 'positive'/'neutral'/'negative'}` |
| `call_scheduled` | Call scheduled | `{datetime, type: 'intro'/'follow-up'}` |
| `call_completed` | Call done | `{duration_mins, notes, outcome}` |
| `meeting_scheduled` | In-person/video meeting | `{datetime, location?, type}` |
| `meeting_completed` | Meeting done | `{notes, outcome}` |
| `linkedin_connected` | Connected on LinkedIn | |
| `referral_requested` | Asked for referral | `{job_id?}` |
| `referral_given` | Got a referral | `{job_id?, to_contact_id?}` |
| `intro_requested` | Asked for intro | `{to_contact_name, to_company?}` |
| `intro_given` | Got an intro | `{to_contact_id?}` |
| `unenrolled` | Removed from sequence | `{reason}` |
| `status_changed` | Outreach status changed | `{from, to}` |
| `note_added` | User added a note | `{note}` |

### Indexes

```sql
CREATE INDEX idx_contact_activities_user_id ON contact_activities(user_id);
CREATE INDEX idx_contact_activities_contact_id ON contact_activities(contact_id);
CREATE INDEX idx_contact_activities_user_contact ON contact_activities(user_id, contact_id);
CREATE INDEX idx_contact_activities_occurred_at ON contact_activities(user_id, occurred_at DESC);
CREATE INDEX idx_contact_activities_type ON contact_activities(user_id, activity_type);
CREATE INDEX idx_contact_activities_message ON contact_activities(message_id)
    WHERE message_id IS NOT NULL;
```

### Query Patterns

```sql
-- Get timeline for a contact
SELECT * FROM contact_activities
WHERE user_id = $1 AND contact_id = $2
ORDER BY occurred_at DESC;

-- Get all responses in the last week
SELECT ca.*, c.first_name, c.last_name, c.company_id
FROM contact_activities ca
JOIN contacts c ON ca.contact_id = c.id
WHERE ca.user_id = $1
  AND ca.activity_type = 'responded'
  AND ca.occurred_at >= NOW() - INTERVAL '7 days';

-- Get recent activity across all contacts
SELECT * FROM contact_activities
WHERE user_id = $1
ORDER BY occurred_at DESC
LIMIT 20;
```

---

## Company Timeline (Derived)

Company-level timeline is **not stored** - it's derived by aggregating job and contact activities:

```sql
-- Get unified company timeline
SELECT
    'job' as source,
    ja.activity_type,
    ja.title,
    ja.notes,
    ja.metadata,
    ja.occurred_at,
    ja.job_id,
    NULL::uuid as contact_id
FROM job_activities ja
JOIN jobs j ON ja.job_id = j.id
WHERE ja.user_id = $1 AND j.company_id = $2

UNION ALL

SELECT
    'contact' as source,
    ca.activity_type,
    ca.title,
    ca.notes,
    ca.metadata,
    ca.occurred_at,
    NULL::uuid as job_id,
    ca.contact_id
FROM contact_activities ca
JOIN contacts c ON ca.contact_id = c.id
WHERE ca.user_id = $1 AND c.company_id = $2

ORDER BY occurred_at DESC
LIMIT 50;
```

This avoids a separate `company_activities` table since company-level events are just aggregations of job and contact events.

---

## Table: `hunt_results`

### Decision: **DROPPED for V2**

| Reason | Details |
|--------|---------|
| Agents removed | No more LangGraph agents, so no `conversation_id` linking needed |
| Hunt is stateless | MCP tools + Claude do matching in-memory; no need to persist intermediate results |
| Matches are ephemeral | AI recommendations are not user state; user decisions go to `job_tracking` / `contact_tracking` |
| Re-runnable | User can always re-run hunt to get fresh recommendations |

**V1 Purpose (now obsolete):**
- Stored job/contact matches from hunt agent to survive page refresh
- Linked to `agent_conversations` for follow-up chat
- Frontend loaded cached results via `GET /api/hunt/{company_id}/results`

**V2 Replacement:**
- Hunt runs via MCP tool, streams matches to UI
- User accepts a match → creates `job_tracking` or `contact_tracking` entry
- No persistence of "AI suggested this" - ephemeral, re-runnable

---

## Table: `outreach_messages`

### Design Decisions

1. **Renamed from `email_messages`** - "outreach" is the domain, not just email
2. **Multi-channel support** - `channel` field supports email, LinkedIn, SMS
3. **Both directions** - Track inbound replies alongside outbound messages
4. **Immutable records** - Messages are what was actually sent/received, never edited

### Schema

```sql
CREATE TABLE outreach_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    sequence_id UUID REFERENCES sequences(id) ON DELETE SET NULL,
    template_id UUID REFERENCES outreach_templates(id) ON DELETE SET NULL,  -- template used as starting point (optional)

    -- Channel & direction
    channel VARCHAR(20) NOT NULL,     -- 'email', 'linkedin', 'sms'
    direction VARCHAR(10) NOT NULL,   -- 'outbound', 'inbound'

    -- Content
    subject TEXT,                     -- NULL for LinkedIn/SMS
    body TEXT NOT NULL,
    attachments JSONB,                -- File attachments [{filename, gcs_key, size_bytes, mime_type}]

    -- Email-specific (NULL for other channels)
    gmail_message_id VARCHAR(255),
    gmail_thread_id VARCHAR(255),

    -- Sequence context (which step generated this)
    sequence_step INT,

    -- Status tracking
    status VARCHAR(20) NOT NULL DEFAULT 'draft',  -- draft, queued, sent, delivered, opened, replied, bounced, failed

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    sent_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    opened_at TIMESTAMPTZ,
    replied_at TIMESTAMPTZ,

    -- Error tracking
    error_message TEXT,
    bounce_type VARCHAR(50)           -- 'hard', 'soft', 'complaint'
);
```

### Status Values

| Status | Description |
|--------|-------------|
| `draft` | Created but not yet approved/sent |
| `queued` | Approved, waiting to be sent |
| `sent` | Sent via Gmail/LinkedIn/SMS API |
| `delivered` | Confirmed delivery (email only) |
| `opened` | Recipient opened (email tracking pixel) |
| `replied` | Recipient replied (detected via inbox monitoring) |
| `bounced` | Email bounced |
| `failed` | Send failed (API error, rate limit, etc.) |

### Indexes

```sql
CREATE INDEX idx_outreach_messages_user_id ON outreach_messages(user_id);
CREATE INDEX idx_outreach_messages_contact_id ON outreach_messages(contact_id);
CREATE INDEX idx_outreach_messages_sequence_id ON outreach_messages(sequence_id)
    WHERE sequence_id IS NOT NULL;
CREATE INDEX idx_outreach_messages_template_id ON outreach_messages(template_id)
    WHERE template_id IS NOT NULL;
CREATE INDEX idx_outreach_messages_status ON outreach_messages(user_id, status);
CREATE INDEX idx_outreach_messages_gmail_thread ON outreach_messages(gmail_thread_id)
    WHERE gmail_thread_id IS NOT NULL;
CREATE INDEX idx_outreach_messages_sent_at ON outreach_messages(user_id, sent_at)
    WHERE sent_at IS NOT NULL;
```

### Query Patterns

```sql
-- Get conversation thread with a contact
SELECT * FROM outreach_messages
WHERE user_id = $1 AND contact_id = $2
ORDER BY COALESCE(sent_at, created_at);

-- Get all messages in a Gmail thread
SELECT * FROM outreach_messages
WHERE gmail_thread_id = $1
ORDER BY sent_at;

-- Get pending drafts for approval
SELECT * FROM outreach_messages
WHERE user_id = $1 AND status = 'draft';

-- Get bounced messages for review
SELECT * FROM outreach_messages
WHERE user_id = $1 AND status = 'bounced';
```

### Tables Renamed

| Old Name | New Name |
|----------|----------|
| `email_messages` | `outreach_messages` |

---

## Table: `outreach_templates`

### Design Decisions

1. **Renamed from `email_templates`** - Consistent with `outreach_messages`
2. **Multi-channel support** - Templates can be for email, LinkedIn, or SMS
3. **User-owned** - Templates belong to users, reusable across sequences
4. **Variable support** - Templates use `{{variable}}` placeholders

### Schema

```sql
CREATE TABLE outreach_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Template identity
    name VARCHAR(255) NOT NULL,
    channel VARCHAR(20) NOT NULL DEFAULT 'email',  -- 'email', 'linkedin', 'sms'
    category VARCHAR(50),             -- 'initial', 'follow_up', 'final', 'custom'

    -- Content
    subject TEXT,                     -- NULL for LinkedIn/SMS
    body TEXT NOT NULL,

    -- Template variables (for UI hints)
    variables JSONB DEFAULT '[]',     -- ['first_name', 'company_name', 'job_title']

    -- Usage tracking
    times_used INT DEFAULT 0,
    last_used_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

### `variables` JSONB Structure

```json
["first_name", "company_name", "job_title", "mutual_connection"]
```

These are extracted from the template body (anything in `{{...}}`) and stored for UI display.

### Category Values

| Category | Description |
|----------|-------------|
| `initial` | First cold outreach message |
| `follow_up` | Follow-up after no response |
| `final` | Last attempt before giving up |
| `custom` | User-defined category |

### Indexes

```sql
CREATE INDEX idx_outreach_templates_user_id ON outreach_templates(user_id);
CREATE INDEX idx_outreach_templates_channel ON outreach_templates(user_id, channel);
CREATE INDEX idx_outreach_templates_category ON outreach_templates(user_id, category);
```

### Tables Renamed

| Old Name | New Name |
|----------|----------|
| `email_templates` | `outreach_templates` |

---

## Table: `notifications`

### Decision: **DROPPED for V2**

| Reason | Details |
|--------|---------|
| Low usage | Only 2 call sites in entire V1 codebase |
| Better alternatives | Admin alerts → email; User events → activity tables |
| Missing infrastructure | Real in-app notifications need WebSockets/SSE |
| Redundant | `job_activities` and `contact_activities` already capture events |

**Current V1 usages (to be replaced):**
1. Admin new application alerts → Send email directly to admins
2. Sequence bounce notifications → Already in `contact_activities` + `outreach_messages.status`

**Future consideration:** If we add real-time notifications, we'd want:
- WebSocket/SSE infrastructure for real-time delivery
- Push notifications (mobile/browser)
- Email digests

At that point, a `notifications` table may make sense, but it would be designed differently.

---

## Table: `applications`

### Purpose

Stores **user onboarding applications** (waitlist/approval system). Not to be confused with job applications - those are tracked in `job_tracking`.

### Design Decisions

1. **Keep as-is** - Simple, clean table that works well
2. **Multiple choice fields with CHECK constraints** - Enforces valid values at DB level
3. **Admin review workflow** - `status`, `reviewed_at`, `reviewed_by`, `admin_notes`
4. **Fraud detection** - `ip_address` for detecting spam/abuse

### Schema

```sql
CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Applicant info
    email VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    linkedin_url VARCHAR(500),

    -- Multiple choice fields (required)
    job_search_stage VARCHAR(50) NOT NULL
        CHECK (job_search_stage IN ('actively_interviewing', 'casually_looking', 'starting_soon', 'just_exploring')),
    urgency VARCHAR(50) NOT NULL
        CHECK (urgency IN ('asap', 'within_3_months', 'just_exploring')),
    current_status VARCHAR(50) NOT NULL
        CHECK (current_status IN ('employed', 'unemployed', 'freelancing', 'student')),

    -- Optional text fields
    referral_source TEXT,
    additional_info TEXT,

    -- Application status & review
    status VARCHAR(50) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved', 'waitlisted')),
    reviewed_at TIMESTAMPTZ,
    reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    admin_notes TEXT,

    -- Fraud detection
    ip_address VARCHAR(45),  -- IPv4 or IPv6

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

### Status Values

| Status | Description |
|--------|-------------|
| `pending` | Awaiting admin review |
| `approved` | Approved - user account can be created |
| `waitlisted` | Not approved yet, may be reconsidered |

### Indexes

```sql
CREATE INDEX idx_applications_email ON applications(email);
CREATE INDEX idx_applications_status ON applications(status);
CREATE INDEX idx_applications_ip_address ON applications(ip_address);
CREATE INDEX idx_applications_created_at ON applications(created_at DESC);
```

### No Changes from V1

This table is clean and works well. No modifications needed for V2.

---

## Supporting Tables

## Table: `api_usage`

### Purpose

Tracks external API consumption for **quota enforcement** and **visibility**. Prevents exhausting paid API credits (Apollo, LLM) and provides usage dashboards.

### Design Decisions

1. **Keep as-is** - Critical for cost control
2. **Unified table** - All services (Apollo, OpenAI, Gmail) in one table
3. **Flexible metadata** - `request_metadata` JSONB for service-specific details

### Schema

```sql
CREATE TABLE api_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Service identification
    service_type VARCHAR(50) NOT NULL,   -- 'apollo', 'gmail', 'openai'
    operation_type VARCHAR(100) NOT NULL, -- 'enrich_organization', 'send_email', 'chat_completion'

    -- Usage metrics
    units_used INTEGER DEFAULT 1,        -- credits for Apollo, calls for Gmail, tokens for OpenAI

    -- Resource context (optional)
    resource_type VARCHAR(50),           -- 'company', 'contact', 'email', 'conversation'
    resource_id VARCHAR(255),            -- ID of the resource operated on

    -- Additional context
    request_metadata JSONB DEFAULT '{}', -- model, prompt_tokens, completion_tokens, etc.

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### Services Tracked

| Service | Unit | Quota Type | Purpose |
|---------|------|------------|---------|
| `apollo` | credits | Monthly global + per-user | Prevent exhausting paid API |
| `openai` | tokens | Daily global + per-user | Cost control for LLM |
| `gmail` | calls | No quota (visibility only) | Track email activity |

### Indexes

```sql
-- For user+service queries with time filtering (monthly/daily aggregations)
CREATE INDEX idx_api_usage_user_service_created ON api_usage(user_id, service_type, created_at);

-- For operation breakdowns
CREATE INDEX idx_api_usage_service_operation ON api_usage(service_type, operation_type);

-- For admin queries (all users by service)
CREATE INDEX idx_api_usage_service_created ON api_usage(service_type, created_at);

-- For user queries (get all usage for a user)
CREATE INDEX idx_api_usage_user_created ON api_usage(user_id, created_at DESC);
```

### No Changes from V1

This table is essential for cost control and works well. No modifications needed for V2.

---

### `scraping_queue` - DROPPED

**Reason**: This table is unused in V1. The scraper microservice uses its own SQLite queue internally (`services/scraper/core/queue/job_queue.py`). The main app never writes to or reads from this PostgreSQL table.

**V2 Approach**: Scrape state is tracked via columns on the `companies` table: `jobs_scrape_status`, `jobs_scrape_error`, `last_jobs_scrape_at`. See the companies table schema above.

---

### `scraper_state` - DROPPED

**Reason**: Same as scraping_queue - unused in main app. This tracked last run times for scrapers, but the scraper microservice manages its own state internally.

## Table: `daily_intelligence_reports`

### Decision: **DROPPED for V2**

| Reason | Details |
|--------|---------|
| Mixed concerns | Table mixed admin metrics with company signals |
| Signals belong on companies | Funding, hiring, news signals are facts about companies |
| Admin metrics can be computed | Sourcing stats derived from existing tables on-demand |
| Denormalized and stale | Company data was duplicated and became stale |

**V1 Purpose (now obsolete):**
- Daily admin report for sourcing pipeline metrics
- Stored denormalized company data with funding/jobs info
- `companies_scraped`, `companies_matched`, `companies_enriched`, `jobs_discovered`

**V2 Replacement:**

1. **Company signals** → `companies.signals` JSONB
   - Funding events (amount, round, date, source)
   - Hiring velocity (job count trends)
   - News items (headlines, dates, URLs)

2. **Admin sourcing metrics** → Compute on-demand or track in `api_usage`
   - Query `companies` table for daily enrichment counts
   - Query `jobs` table for daily discovery counts
   - Optional: Add `service_type='sourcing'` to `api_usage` for tracking
