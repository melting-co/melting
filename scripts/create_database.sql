-- Melting Database Schema V2
-- Creates all tables for the job search automation platform (V2 rewrite)
-- Run this script to initialize a fresh database
--
-- Schema Version: v2.19.0
-- Last Updated: 2026-04-18
--
-- Version History:
-- v2.19.0 - Rename applications/tasks/api_usage tables, companies.signals column
-- v2.17.0 - Add agent chat tables, credit_balance_cents, platform_credits
-- v2.13.0 - Create interviews table for first-class interview tracking
-- v2.12.0 - Rename gmail_* columns to external_* for multi-channel support, drop gmail_thread_ids
-- v2.11.0 - Add alternative_sources column for fallback career page URLs
-- v2.10.0 - Add pending_signals table for raw-first signal extraction pipeline
-- v2.9.0 - Consolidate job_board_url into career_page_url
-- v2.8.0 - Add application automation fields to job_tracking
-- v2.7.0 - Standardize hiring signal_type from 'new_jobs' to 'hiring'
-- v2.6.0 - Migrate profile JSONB to new schema for AI-assisted onboarding
-- v2.5.0 - Add listing_removed_at to jobs for tracking removed listings
-- v2.4.0 - Add scraper_runs table for tracking signal scraper executions
-- v2.3.0 - Add signals table for funding/hiring signals from scrapers
-- v2.2.0 - Add OAuth 2.1 tables for MCP server authentication
-- v2.1.0 - Allow terminal enrollment statuses without sequence_id (fix Outreach tab bug)
-- v2.0.0 - Complete V2 rewrite: consolidated JSONB fields, global entities pattern,
--          unified contact_tracking with sequence enrollment, dropped unused tables
--
-- V2 Design Changes:
-- - users: consolidated resume/profile/gmail into JSONB columns
-- - companies: enrichment and signals in JSONB, simplified status fields
-- - contacts: now global (no user_id), user relationship in contact_tracking
-- - jobs: enrichment in JSONB, simplified fields
-- - company_tracking: renamed from user_companies, simplified to interest tracking
-- - job_tracking: renamed from user_jobs, simplified with offer JSONB
-- - contact_tracking: merged sequence_enrollments, includes generated is_enrolled column
-- - sequences: steps in JSONB (no separate sequence_steps table)
-- - outreach_messages: renamed from email_messages
-- - outreach_templates: renamed from email_templates
-- - contact_activities: new table for contact timeline
--
-- Dropped Tables:
-- - hunt_results (ephemeral, not persisted)
-- - notifications (low usage, better alternatives)
-- - daily_intelligence_reports (signals on companies, metrics computed on-demand)
-- - scraping_queue (scraper microservice uses own SQLite queue)
-- - scraper_state (scraper manages own state)
-- - agent_conversations, agent_messages (agents removed in V2)
-- - sequence_enrollments (merged into contact_tracking)
-- - sequence_steps (merged into sequences.steps JSONB)
-- - contact_enrichments (merged into contacts)
-- - user_contacts (replaced by contact_tracking)
-- - contact_relationships (replaced by contact_tracking)
--
-- NOTE: This file represents the V2 schema.
-- For test database setup, this file is run directly.

-- ============================================
-- EXTENSIONS
-- ============================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- Fuzzy text matching for contact search

-- ============================================
-- SCHEMA MIGRATIONS TRACKING
-- ============================================

-- Schema migrations tracking table 
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(20) PRIMARY KEY,
    description TEXT,
    applied_at TIMESTAMPTZ DEFAULT NOW(),
    applied_by VARCHAR(255) DEFAULT CURRENT_USER,
    status VARCHAR(20) DEFAULT 'completed'
);

-- ============================================
-- FUNCTIONS AND TRIGGERS
-- ============================================

-- Update updated_at timestamp automatically
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ============================================
-- USERS AND AUTHENTICATION
-- ============================================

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

    -- Resume (consolidated JSONB)
    -- Structure: { text, gcs_key, gcs_bucket, file_name, size_bytes, uploaded_at }
    resume JSONB DEFAULT NULL,

    -- Profile (AI context for assistant)
    -- Structure: {
    --   WHO: background, work_history[{company,title,start_date,end_date,highlights[]}],
    --        top_skills[], experience_years, seniority, function
    --   WHAT: target_roles[], min_salary, remote_preference, locations[],
    --         company_stages[], company_sizes[], industries[]
    --   HOW: pitch, differentiators[], tone
    --   WHY: goals[], values[]
    --   META: last_edited_at
    -- }
    profile JSONB DEFAULT NULL,

    -- Gmail OAuth (consolidated JSONB)
    -- Structure: { email, access_token_encrypted, refresh_token_encrypted, token_expires_at, connected_at }
    gmail JSONB DEFAULT NULL,

    -- Credit balance (cents). New users get $5.00 free (500 cents).
    credit_balance_cents INTEGER NOT NULL DEFAULT 500,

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

-- Users indexes
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_active ON users(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_users_profile_function ON users ((profile->>'function'));
CREATE INDEX idx_users_password_reset_token ON users(password_reset_token_hash)
    WHERE password_reset_token_hash IS NOT NULL;

-- Trigger for users table
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- GMAIL TEST USER REQUESTS
-- ============================================

CREATE TABLE gmail_test_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved')),
    requested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    resolved_by UUID REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_gmail_test_requests_status ON gmail_test_requests(status);
CREATE INDEX idx_gmail_test_requests_user_id ON gmail_test_requests(user_id);

CREATE TRIGGER update_gmail_test_requests_updated_at
    BEFORE UPDATE ON gmail_test_requests
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- MCP OAUTH TABLES (OAuth 2.1 support)
-- ============================================

-- OAuth clients (public + registered via Dynamic Client Registration)
CREATE TABLE mcp_oauth_clients (
    client_id VARCHAR(255) PRIMARY KEY,  -- URL for CIMD clients, generated ID for registered
    client_name VARCHAR(255) NOT NULL,
    redirect_uris JSONB NOT NULL,        -- Array of allowed redirect URIs
    grant_types JSONB DEFAULT '["authorization_code", "refresh_token"]',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Authorization codes (single-use, PKCE required)
CREATE TABLE mcp_oauth_authorization_codes (
    code_hash VARCHAR(64) PRIMARY KEY,   -- SHA-256 hash of the code
    client_id VARCHAR(255) NOT NULL REFERENCES mcp_oauth_clients(client_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    redirect_uri TEXT NOT NULL,
    code_challenge VARCHAR(128) NOT NULL,
    code_challenge_method VARCHAR(10) NOT NULL DEFAULT 'S256',
    scope TEXT,
    resource TEXT,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ
);

CREATE INDEX idx_mcp_oauth_codes_expires ON mcp_oauth_authorization_codes(expires_at);

-- User consent records (skip consent for repeat authorizations)
-- Scopes stored as sorted JSONB array to ensure consistent uniqueness checks
CREATE TABLE mcp_oauth_consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_id VARCHAR(255) NOT NULL REFERENCES mcp_oauth_clients(client_id) ON DELETE CASCADE,
    scopes JSONB NOT NULL,               -- Sorted array: ["mcp:read", "mcp:write"]
    granted_at TIMESTAMPTZ DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    UNIQUE(user_id, client_id, scopes)
);

CREATE INDEX idx_mcp_oauth_consents_user ON mcp_oauth_consents(user_id) WHERE revoked_at IS NULL;

-- Tokens (for revocation tracking and refresh token rotation)
CREATE TABLE mcp_oauth_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id VARCHAR(255) NOT NULL REFERENCES mcp_oauth_clients(client_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    access_token_jti VARCHAR(64) UNIQUE NOT NULL,
    refresh_token_hash VARCHAR(64) UNIQUE,
    -- Grace period support for refresh token rotation
    previous_refresh_token_hash VARCHAR(64),
    previous_token_expires_at TIMESTAMPTZ,
    scope TEXT,
    resource TEXT,
    access_token_expires_at TIMESTAMPTZ NOT NULL,
    refresh_token_expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_mcp_oauth_tokens_user ON mcp_oauth_tokens(user_id);
CREATE INDEX idx_mcp_oauth_tokens_refresh ON mcp_oauth_tokens(refresh_token_hash) WHERE revoked_at IS NULL;
CREATE INDEX idx_mcp_oauth_tokens_jti ON mcp_oauth_tokens(access_token_jti);

-- Helper function to normalize scope strings to sorted arrays
-- Usage: SELECT normalize_scopes('mcp:write mcp:read') → '["mcp:read", "mcp:write"]'
CREATE OR REPLACE FUNCTION normalize_scopes(scope_string TEXT)
RETURNS JSONB AS $$
BEGIN
    RETURN (
        SELECT COALESCE(jsonb_agg(scope ORDER BY scope), '[]'::jsonb)
        FROM unnest(string_to_array(scope_string, ' ')) AS scope
        WHERE scope != ''
    );
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- ============================================
-- COMPANIES
-- ============================================

CREATE TABLE companies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    domain VARCHAR(255),
    website TEXT,
    career_page_url TEXT,
    alternative_sources TEXT[],  -- Fallback URLs if primary career_page_url fails
    logo_url TEXT,

    -- Basic info
    description TEXT,
    industry VARCHAR(100),
    company_size VARCHAR(50),
    location VARCHAR(255),

    -- Jobs discovery status (scraping all jobs at company)
    jobs_scrape_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    jobs_scrape_error TEXT,
    last_jobs_scrape_at TIMESTAMPTZ,
    jobs_discovery_count INT DEFAULT 0,  -- Attempts in current 24h window
    jobs_discovery_reset_at TIMESTAMPTZ,  -- When the 24h window started

    -- Contact discovery status
    contact_search_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    contact_search_error TEXT,
    last_contact_search_at TIMESTAMPTZ,

    -- Apollo enrichment (consolidated JSONB)
    -- Structure: { revenue, funding_stage, funding_total, phone, technologies[], employee_count }
    apollo_id VARCHAR(255),
    enrichment JSONB,
    enriched_at TIMESTAMPTZ,

    -- Research report (Claude web search)
    -- Structure: { executive_summary, key_facts{}, leadership, products_technology,
    --              funding_investors, customers_use_cases, market_competition, culture,
    --              strategic_outlook, sources[] }
    research_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    research_report JSONB,
    research_generated_at TIMESTAMPTZ,

    -- News discovery
    news_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    news_error TEXT,
    blog_url TEXT,
    news_updated_at TIMESTAMPTZ,

    -- Signals (funding, hiring, news events)
    -- Structure: { funding: { amount, round, date, source, investors[] },
    --              hiring: { open_roles_count, engineering_roles, growth_signal, last_checked },
    --              news: [{ headline, date, url, source }] }
    signals_snapshot JSONB,
    signals_updated_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Companies indexes
CREATE INDEX idx_companies_name ON companies(name);
CREATE INDEX idx_companies_domain ON companies(domain);
CREATE INDEX idx_companies_apollo_id ON companies(apollo_id);
CREATE UNIQUE INDEX idx_companies_domain_lower ON companies(LOWER(domain)) WHERE domain IS NOT NULL;
CREATE INDEX idx_companies_jobs_scrape_status ON companies(jobs_scrape_status);
CREATE INDEX idx_companies_contact_search_status ON companies(contact_search_status)
    WHERE contact_search_status IS NOT NULL;

-- Trigger for companies table
CREATE TRIGGER update_companies_updated_at
    BEFORE UPDATE ON companies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- COMPANY NEWS
-- ============================================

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

-- Company news indexes
CREATE INDEX idx_company_news_company ON company_news(company_id);
CREATE INDEX idx_company_news_date ON company_news(published_date DESC);

-- ============================================
-- SIGNALS (Funding/Hiring signals from scrapers)
-- ============================================

CREATE TABLE signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,  -- NULL until processed

    -- Company info (for matching)
    company_name VARCHAR(255) NOT NULL,
    company_domain VARCHAR(255),

    -- Signal classification
    category VARCHAR(50) NOT NULL,    -- company_funding, company_hiring
    signal_type VARCHAR(50) NOT NULL, -- funding, hiring, news

    -- Source info
    source VARCHAR(50) NOT NULL,      -- techcrunch, builtin_nyc, yc, venturefizz, startups_gallery
    source_url TEXT NOT NULL,

    -- Content
    title TEXT NOT NULL,
    signal_date DATE,
    data JSONB,                       -- Additional structured data (amount, round, lead_investor, etc.)

    -- Processing state
    processed_at TIMESTAMPTZ,         -- NULL = unprocessed

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Signals indexes
CREATE UNIQUE INDEX idx_signals_dedup ON signals(LOWER(company_name), signal_type, signal_date);
CREATE INDEX idx_signals_company_id ON signals(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX idx_signals_unprocessed ON signals(created_at) WHERE processed_at IS NULL;
CREATE INDEX idx_signals_source ON signals(source);
CREATE INDEX idx_signals_source_url ON signals(source_url);
CREATE INDEX idx_signals_category ON signals(category);
CREATE INDEX idx_signals_company_domain ON signals(company_domain) WHERE company_domain IS NOT NULL;

-- ============================================
-- SCRAPER RUNS (Track signal scraper executions)
-- ============================================

CREATE TABLE scraper_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source VARCHAR(50) NOT NULL,
    run_type VARCHAR(20) NOT NULL DEFAULT 'manual',
    status VARCHAR(20) NOT NULL DEFAULT 'running',

    -- Upload results
    signals_scraped INT DEFAULT 0,
    signals_uploaded INT DEFAULT 0,
    duplicates_skipped INT DEFAULT 0,

    -- Process results (NULL until processed)
    signals_processed INT,
    signals_linked INT,
    signals_unlinked INT,

    -- Error tracking
    error_message TEXT,

    -- Flexible metadata
    client_metadata JSONB,

    -- Timestamps
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Scraper runs indexes
CREATE INDEX idx_scraper_runs_source ON scraper_runs(source);
CREATE INDEX idx_scraper_runs_status ON scraper_runs(status);
CREATE INDEX idx_scraper_runs_started_at ON scraper_runs(started_at DESC);
CREATE INDEX idx_scraper_runs_source_started ON scraper_runs(source, started_at DESC);

-- ============================================
-- PENDING SIGNALS (Raw extracted signals awaiting resolution)
-- ============================================

CREATE TABLE pending_signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Signal data (mirrors signals table fields)
    company_name VARCHAR(255) NOT NULL,
    company_domain VARCHAR(255),
    category VARCHAR(50) NOT NULL,        -- "company_funding" | "company_hiring"
    signal_type VARCHAR(50) NOT NULL,     -- "funding" | "hiring" | "news"
    source VARCHAR(50) NOT NULL,
    source_url TEXT NOT NULL,
    title TEXT NOT NULL,
    signal_date DATE,
    data JSONB,

    -- Resolution tracking
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,
    resolved_at TIMESTAMPTZ,
    resolution_method VARCHAR(20),              -- 'search', 'apollo', 'manual'

    -- Error tracking
    error_count INT DEFAULT 0,
    last_error TEXT,

    -- Metadata
    extracted_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Deduplication
    UNIQUE(source, source_url)
);

-- Pending signals indexes
CREATE INDEX idx_pending_signals_unresolved ON pending_signals(created_at)
    WHERE company_id IS NULL;
CREATE INDEX idx_pending_signals_source ON pending_signals(source);

-- ============================================
-- CONTACTS (Global - no user_id)
-- ============================================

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

    -- Enrichment (Apollo data - full response)
    apollo_id VARCHAR(255),
    enrichment JSONB,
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

-- Contacts indexes
CREATE INDEX idx_contacts_company_id ON contacts(company_id);
CREATE INDEX idx_contacts_email ON contacts(email) WHERE email IS NOT NULL;
CREATE INDEX idx_contacts_linkedin ON contacts(linkedin_url) WHERE linkedin_url IS NOT NULL;
CREATE INDEX idx_contacts_apollo_id ON contacts(apollo_id) WHERE apollo_id IS NOT NULL;
CREATE INDEX idx_contacts_seniority ON contacts(seniority) WHERE seniority IS NOT NULL;
CREATE INDEX idx_contacts_department ON contacts(department) WHERE department IS NOT NULL;

-- Full-text search on contact name
CREATE INDEX idx_contacts_name_fts ON contacts USING gin(
    to_tsvector('english', COALESCE(first_name, '') || ' ' || COALESCE(last_name, ''))
);

-- Trigram indexes for fuzzy contact search (typo tolerance)
CREATE INDEX idx_contacts_name_trgm ON contacts
    USING gin ((COALESCE(first_name, '') || ' ' || COALESCE(last_name, '')) gin_trgm_ops);
CREATE INDEX idx_contacts_title_trgm ON contacts
    USING gin (title gin_trgm_ops);

-- Trigger for contacts table
CREATE TRIGGER update_contacts_updated_at
    BEFORE UPDATE ON contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- JOBS (Global - company-owned)
-- ============================================

CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Core job data (for display + filtering)
    title VARCHAR(500) NOT NULL,
    location VARCHAR(255),
    department VARCHAR(100),      -- engineering, sales, marketing (optional)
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
    -- Structure: { description, requirements[], benefits[], tech_stack[], visa_sponsorship,
    --              equity, team_size, reports_to }
    enrichment JSONB,
    enrichment_status VARCHAR(20),  -- 'processing', 'complete', 'failed'
    enrichment_error TEXT,
    enriched_at TIMESTAMPTZ,

    -- Scraper metadata
    source VARCHAR(50),           -- greenhouse, lever, ashby, yc, dover, career_page
    external_id VARCHAR(255),     -- job ID from source platform

    -- Job lifecycle
    is_active BOOLEAN DEFAULT TRUE,
    deactivated_at TIMESTAMPTZ,
    listing_removed_at TIMESTAMPTZ,  -- When job disappeared from career page (NULL = still listed)

    -- Dates
    posted_at TIMESTAMPTZ,                    -- when company posted (if obtainable, nullable)
    discovered_at TIMESTAMPTZ DEFAULT NOW(),  -- when we found it

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- Prevent duplicate jobs
    CONSTRAINT unique_job_per_company UNIQUE (company_id, application_url)
);

-- Jobs indexes
CREATE INDEX idx_jobs_company_id ON jobs(company_id);
CREATE INDEX idx_jobs_is_active ON jobs(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_jobs_discovered_at ON jobs(discovered_at);
CREATE INDEX idx_jobs_source ON jobs(source);
CREATE INDEX idx_jobs_listing_removed_at ON jobs(listing_removed_at)
    WHERE listing_removed_at IS NOT NULL;

-- Filtering indexes
CREATE INDEX idx_jobs_department ON jobs(department) WHERE department IS NOT NULL;
CREATE INDEX idx_jobs_seniority ON jobs(seniority) WHERE seniority IS NOT NULL;
CREATE INDEX idx_jobs_remote_policy ON jobs(remote_policy) WHERE remote_policy IS NOT NULL;

-- Full-text search indexes
CREATE INDEX idx_jobs_title_fts ON jobs USING gin(to_tsvector('english', title));

-- Trigger for jobs table
CREATE TRIGGER update_jobs_updated_at
    BEFORE UPDATE ON jobs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- COMPANY TRACKING (User-Company Junction)
-- ============================================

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

-- Company tracking indexes
CREATE INDEX idx_company_tracking_user_id ON company_tracking(user_id);
CREATE INDEX idx_company_tracking_company_id ON company_tracking(company_id);
CREATE INDEX idx_company_tracking_interest ON company_tracking(user_id, interest_level);

-- Trigger for company_tracking table
CREATE TRIGGER update_company_tracking_updated_at
    BEFORE UPDATE ON company_tracking
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- JOB TRACKING (User-Job Junction)
-- ============================================

CREATE TABLE job_tracking (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- Pipeline status
    status VARCHAR(50) DEFAULT 'saved',  -- saved, applied, interviewing, offer, rejected, withdrawn

    -- Key dates
    applied_at TIMESTAMPTZ,

    -- User notes
    notes TEXT,

    -- Offer details (when status = 'offer')
    -- Structure: { salary, equity, bonus, start_date, deadline, notes }
    offer JSONB,

    -- Application automation fields
    -- NOTE: jobs.application_url is the job LISTING page
    -- form_url is the actual APPLICATION FORM discovered by the extension
    form_url TEXT,                           -- Actual apply form URL (may differ from job listing URL)
    application_state VARCHAR(50),           -- null | 'draft' | 'submitted' | 'failed'
    application_submitted_at TIMESTAMPTZ,    -- When successfully submitted
    application_draft JSONB,                 -- Saved fill values and form structure
    application_error TEXT,                  -- Error message if failed

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (user_id, job_id)
);

-- Job tracking indexes
CREATE INDEX idx_job_tracking_user_id ON job_tracking(user_id);
CREATE INDEX idx_job_tracking_job_id ON job_tracking(job_id);
CREATE INDEX idx_job_tracking_status ON job_tracking(user_id, status);
CREATE INDEX idx_job_tracking_applied ON job_tracking(user_id, applied_at)
    WHERE applied_at IS NOT NULL;

-- Application automation indexes
CREATE INDEX idx_job_tracking_application_state ON job_tracking(user_id, application_state)
    WHERE application_state IS NOT NULL;
CREATE INDEX idx_job_tracking_form_url ON job_tracking(user_id, form_url)
    WHERE form_url IS NOT NULL;

-- Trigger for job_tracking table
CREATE TRIGGER update_job_tracking_updated_at
    BEFORE UPDATE ON job_tracking
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- SEQUENCES (One per user+company)
-- ============================================

CREATE TABLE sequences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Sequence definition
    name VARCHAR(255) DEFAULT 'Outreach Sequence',
    status VARCHAR(20) DEFAULT 'draft',  -- draft, active, paused, completed

    -- Steps definition (flexible JSONB)
    -- Structure: [{ step_number, delay_days, template_id, subject_override, description }]
    steps JSONB NOT NULL DEFAULT '[]',

    -- Completion settings
    final_response_window_days INT DEFAULT 7,  -- Days to wait after last step for response

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- One sequence per user+company
    UNIQUE(user_id, company_id)
);

-- Sequences indexes
CREATE INDEX idx_sequences_user_id ON sequences(user_id);
CREATE INDEX idx_sequences_company_id ON sequences(company_id);
CREATE INDEX idx_sequences_status ON sequences(user_id, status);

-- Trigger for sequences table
CREATE TRIGGER update_sequences_updated_at
    BEFORE UPDATE ON sequences
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- OUTREACH MESSAGES (renamed from email_messages)
-- ============================================

CREATE TABLE outreach_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    sequence_id UUID REFERENCES sequences(id) ON DELETE SET NULL,
    template_id UUID,  -- template used as starting point (optional, references outreach_templates)

    -- Channel & direction
    channel VARCHAR(20) NOT NULL,     -- 'email', 'linkedin', 'sms'
    direction VARCHAR(10) NOT NULL,   -- 'outbound', 'inbound'

    -- Content
    subject TEXT,                     -- NULL for LinkedIn/SMS
    body TEXT NOT NULL,
    attachments JSONB,                -- File attachments [{filename, gcs_key, size_bytes, mime_type}]

    -- Channel-specific external IDs (NULL for other channels)
    external_message_id VARCHAR(255),
    external_thread_id VARCHAR(255),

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

-- Outreach messages indexes
CREATE INDEX idx_outreach_messages_user_id ON outreach_messages(user_id);
CREATE INDEX idx_outreach_messages_contact_id ON outreach_messages(contact_id);
CREATE INDEX idx_outreach_messages_sequence_id ON outreach_messages(sequence_id)
    WHERE sequence_id IS NOT NULL;
CREATE INDEX idx_outreach_messages_template_id ON outreach_messages(template_id)
    WHERE template_id IS NOT NULL;
CREATE INDEX idx_outreach_messages_status ON outreach_messages(user_id, status);
CREATE INDEX idx_outreach_messages_external_thread ON outreach_messages(external_thread_id)
    WHERE external_thread_id IS NOT NULL;
CREATE INDEX idx_outreach_messages_sent_at ON outreach_messages(user_id, sent_at)
    WHERE sent_at IS NOT NULL;

-- Trigger for outreach_messages table
CREATE TRIGGER update_outreach_messages_updated_at
    BEFORE UPDATE ON outreach_messages
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- CONTACT TRACKING (User-Contact Junction + Sequence Enrollment)
-- ============================================

CREATE TABLE contact_tracking (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- =========================================================================
    -- RELATIONSHIP STATE (user-controlled, independent of enrollment)
    -- =========================================================================

    -- Relationship warmth: how well do we know this person?
    temperature VARCHAR(20) DEFAULT 'cold',  -- 'cold', 'warm', 'hot'

    -- User bookmark
    is_starred BOOLEAN DEFAULT FALSE,

    -- User's relationship data
    notes TEXT,
    tags TEXT[],              -- ['referral', 'warm-intro', 'met-at-conference']
    how_we_met TEXT,
    can_refer_me BOOLEAN DEFAULT FALSE,

    -- Communication history (updated on any message, not just sequences)
    times_contacted INT DEFAULT 0,        -- count of emails sent to this contact
    last_contacted_at TIMESTAMPTZ,        -- when we last sent them a message
    last_response_at TIMESTAMPTZ,         -- when they last responded to us

    -- =========================================================================
    -- ENROLLMENT STATE (system-controlled, nullable = not enrolled)
    -- =========================================================================

    -- Active sequence (NULL = not enrolled in any sequence)
    sequence_id UUID REFERENCES sequences(id) ON DELETE SET NULL,

    -- Enrollment status (NULL when sequence_id is NULL)
    -- 'draft_pending' = draft waiting for user approval
    -- 'awaiting_response' = sent, waiting for response or next step
    -- 'paused' = user paused this enrollment
    enrollment_status VARCHAR(20),

    -- Sequence progress
    current_step INT DEFAULT 0,
    next_step_at TIMESTAMPTZ,
    draft_message_id UUID REFERENCES outreach_messages(id) ON DELETE SET NULL,

    -- LinkedIn outreach
    linkedin_outreach_status VARCHAR(20),   -- NULL, 'connect_sent'
    linkedin_connect_sent_at TIMESTAMPTZ,

    -- Error tracking
    error_message TEXT,
    error_count INT DEFAULT 0,

    -- =========================================================================
    -- TIMESTAMPS
    -- =========================================================================
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (user_id, contact_id),

    -- Constraint: active enrollments require status, but terminal statuses allowed without sequence
    CONSTRAINT enrollment_requires_sequence CHECK (
        sequence_id IS NULL
        OR (sequence_id IS NOT NULL AND enrollment_status IS NOT NULL)
    )
);

-- Contact tracking indexes
CREATE INDEX idx_contact_tracking_user_id ON contact_tracking(user_id);
CREATE INDEX idx_contact_tracking_contact_id ON contact_tracking(contact_id);

-- Relationship queries
CREATE INDEX idx_contact_tracking_temperature ON contact_tracking(user_id, temperature);
CREATE INDEX idx_contact_tracking_starred ON contact_tracking(user_id)
    WHERE is_starred = TRUE;

-- Enrollment queries
CREATE INDEX idx_contact_tracking_sequence_id ON contact_tracking(sequence_id)
    WHERE sequence_id IS NOT NULL;
CREATE INDEX idx_contact_tracking_enrolled ON contact_tracking(user_id)
    WHERE sequence_id IS NOT NULL;
CREATE INDEX idx_contact_tracking_enrollment_status ON contact_tracking(user_id, enrollment_status)
    WHERE enrollment_status IS NOT NULL;

-- Background task: contacts ready for next step
CREATE INDEX idx_contact_tracking_next_step ON contact_tracking(next_step_at)
    WHERE enrollment_status = 'awaiting_response' AND next_step_at IS NOT NULL;

-- Pending drafts
CREATE INDEX idx_contact_tracking_drafts ON contact_tracking(user_id)
    WHERE enrollment_status = 'draft_pending';

-- Trigger for contact_tracking table
CREATE TRIGGER update_contact_tracking_updated_at
    BEFORE UPDATE ON contact_tracking
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- OUTREACH TEMPLATES (renamed from email_templates)
-- ============================================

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
    -- Structure: ['first_name', 'company_name', 'job_title']
    variables JSONB DEFAULT '[]',

    -- Attachment settings
    attach_resume BOOLEAN DEFAULT FALSE,  -- Attach user's resume when sending

    -- Usage tracking
    times_used INT DEFAULT 0,
    last_used_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Outreach templates indexes
CREATE INDEX idx_outreach_templates_user_id ON outreach_templates(user_id);
CREATE INDEX idx_outreach_templates_channel ON outreach_templates(user_id, channel);
CREATE INDEX idx_outreach_templates_category ON outreach_templates(user_id, category);

-- Trigger for outreach_templates table
CREATE TRIGGER update_outreach_templates_updated_at
    BEFORE UPDATE ON outreach_templates
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Add FK from outreach_messages to outreach_templates now that both tables exist
ALTER TABLE outreach_messages
    ADD CONSTRAINT fk_outreach_messages_template
    FOREIGN KEY (template_id) REFERENCES outreach_templates(id) ON DELETE SET NULL;

-- ============================================
-- JOB ACTIVITIES
-- ============================================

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

-- Job activities indexes
CREATE INDEX idx_job_activities_user_id ON job_activities(user_id);
CREATE INDEX idx_job_activities_job_id ON job_activities(job_id);
CREATE INDEX idx_job_activities_user_job ON job_activities(user_id, job_id);
CREATE INDEX idx_job_activities_occurred_at ON job_activities(user_id, occurred_at DESC);
CREATE INDEX idx_job_activities_type ON job_activities(user_id, activity_type);
CREATE INDEX idx_job_activities_contact ON job_activities(contact_id)
    WHERE contact_id IS NOT NULL;

-- ============================================
-- CONTACT ACTIVITIES
-- ============================================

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

-- Contact activities indexes
CREATE INDEX idx_contact_activities_user_id ON contact_activities(user_id);
CREATE INDEX idx_contact_activities_contact_id ON contact_activities(contact_id);
CREATE INDEX idx_contact_activities_user_contact ON contact_activities(user_id, contact_id);
CREATE INDEX idx_contact_activities_occurred_at ON contact_activities(user_id, occurred_at DESC);
CREATE INDEX idx_contact_activities_type ON contact_activities(user_id, activity_type);
CREATE INDEX idx_contact_activities_message ON contact_activities(message_id)
    WHERE message_id IS NOT NULL;

-- ============================================
-- APPLICATIONS (Waitlist/Invite System)
-- ============================================

CREATE TABLE signup_applications (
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
        CHECK (status IN ('pending', 'approved', 'waitlisted', 'rejected')),
    reviewed_at TIMESTAMPTZ,
    reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    admin_notes TEXT,

    -- Fraud detection
    ip_address VARCHAR(45),  -- IPv4 or IPv6

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Signup applications indexes
CREATE INDEX idx_signup_applications_email ON signup_applications(email);
CREATE INDEX idx_signup_applications_status ON signup_applications(status);
CREATE INDEX idx_signup_applications_ip_address ON signup_applications(ip_address);
CREATE INDEX idx_signup_applications_created_at ON signup_applications(created_at DESC);

-- ============================================
-- API USAGE (All External APIs)
-- ============================================

CREATE TABLE external_api_usage (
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

-- External API usage indexes
-- For user+service queries with time filtering (monthly/daily aggregations)
CREATE INDEX idx_external_api_usage_user_service_created ON external_api_usage(user_id, service_type, created_at);

-- For operation breakdowns
CREATE INDEX idx_external_api_usage_service_operation ON external_api_usage(service_type, operation_type);

-- For admin queries (all users by service)
CREATE INDEX idx_external_api_usage_service_created ON external_api_usage(service_type, created_at);

-- For user queries (get all usage for a user)
CREATE INDEX idx_external_api_usage_user_created ON external_api_usage(user_id, created_at DESC);

-- ============================================
-- TASKS TABLE
-- ============================================

CREATE TABLE user_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Content
    title VARCHAR(255) NOT NULL,
    description TEXT,

    -- Classification
    type VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',

    -- Scheduling
    due_date TIMESTAMPTZ,

    -- Entity links
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    job_id UUID REFERENCES jobs(id) ON DELETE CASCADE,
    contact_id UUID REFERENCES contacts(id) ON DELETE CASCADE,

    -- Source reference (for dedup + auto-completion)
    source_id UUID,

    -- Timestamps
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_user_tasks_user_status ON user_tasks(user_id, status);
CREATE INDEX idx_user_tasks_user_type ON user_tasks(user_id, type);
CREATE INDEX idx_user_tasks_user_company ON user_tasks(user_id, company_id) WHERE company_id IS NOT NULL;
CREATE INDEX idx_user_tasks_user_due_date ON user_tasks(user_id, due_date) WHERE due_date IS NOT NULL;
CREATE INDEX idx_user_tasks_source ON user_tasks(user_id, type, source_id) WHERE source_id IS NOT NULL;
CREATE INDEX idx_user_tasks_user_job ON user_tasks(user_id, type, job_id) WHERE job_id IS NOT NULL;
CREATE INDEX idx_user_tasks_user_contact ON user_tasks(user_id, type, contact_id) WHERE contact_id IS NOT NULL;

CREATE TRIGGER update_user_tasks_updated_at
    BEFORE UPDATE ON user_tasks
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- INTERVIEWS (First-class interview tracking)
-- ============================================

CREATE TABLE interviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID REFERENCES jobs(id) ON DELETE SET NULL,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,

    -- Scheduling
    scheduled_at TIMESTAMPTZ NOT NULL,
    duration_minutes INT DEFAULT 60,
    location TEXT,

    -- Type and status
    interview_type VARCHAR(30) NOT NULL,
    round_number INT DEFAULT 1,
    status VARCHAR(20) DEFAULT 'scheduled',

    -- Outcome (after completion)
    outcome VARCHAR(20),
    outcome_notes TEXT,

    -- User notes
    prep_notes TEXT,
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_interviews_user_id ON interviews(user_id);
CREATE INDEX idx_interviews_job_id ON interviews(job_id);
CREATE INDEX idx_interviews_company_id ON interviews(company_id);
CREATE INDEX idx_interviews_scheduled_at ON interviews(scheduled_at);
CREATE INDEX idx_interviews_status ON interviews(status);

CREATE TRIGGER update_interviews_updated_at
    BEFORE UPDATE ON interviews
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- AGENT CHAT TABLES
-- ============================================

-- chat_sessions
CREATE TABLE chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'archived')),
    model VARCHAR(100) NOT NULL DEFAULT 'claude-sonnet-4-6',
    ma_agent_id VARCHAR(100),
    ma_session_id VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_chat_sessions_user_status ON chat_sessions(user_id, status);
CREATE INDEX idx_chat_sessions_user_updated ON chat_sessions(user_id, updated_at DESC);

CREATE TRIGGER update_chat_sessions_updated_at
    BEFORE UPDATE ON chat_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- agent_runs (must be created before chat_messages due to FK)
CREATE TABLE agent_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,
    ma_session_id VARCHAR(100),
    type VARCHAR(20) NOT NULL DEFAULT 'chat'
        CHECK (type IN ('chat', 'workflow')),
    status VARCHAR(20) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'review_pending', 'completed', 'failed', 'cancelled', 'interrupted')),
    workflow_name VARCHAR(100),
    workflow_params JSONB,
    review_items JSONB,
    model VARCHAR(100) NOT NULL,
    error TEXT,
    retry_count INTEGER DEFAULT 0,
    total_input_tokens INTEGER DEFAULT 0,
    total_output_tokens INTEGER DEFAULT 0,
    total_cost_cents NUMERIC(10, 4) DEFAULT 0,
    tool_call_count INTEGER DEFAULT 0,
    session_hours NUMERIC(6, 4) DEFAULT 0,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_agent_runs_user_status ON agent_runs(user_id, status);
CREATE INDEX idx_agent_runs_user_active ON agent_runs(user_id)
    WHERE status IN ('running', 'review_pending');
CREATE INDEX idx_agent_runs_session ON agent_runs(session_id);
CREATE INDEX idx_agent_runs_company ON agent_runs(company_id) WHERE company_id IS NOT NULL;

CREATE TRIGGER update_agent_runs_updated_at
    BEFORE UPDATE ON agent_runs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- chat_messages (after agent_runs for FK)
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    agent_run_id UUID REFERENCES agent_runs(id) ON DELETE SET NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT,
    tool_calls JSONB,
    tool_results JSONB,
    model VARCHAR(100),
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost_cents NUMERIC(10, 4),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_chat_messages_session ON chat_messages(session_id, created_at);
CREATE INDEX idx_chat_messages_run ON chat_messages(agent_run_id);

-- ============================================
-- PLATFORM CREDITS
-- ============================================

-- Single-row table storing the platform-wide credit balance.
-- Mirrors the actual Anthropic API account balance. Admin sets it manually.
CREATE TABLE platform_credits (
    id INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    balance_cents INTEGER NOT NULL DEFAULT 0,
    initial_balance_cents INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO platform_credits (id, balance_cents, initial_balance_cents)
VALUES (1, 0, 0)
ON CONFLICT (id) DO NOTHING;

-- ============================================
-- SCHEMA VERSION REGISTRATION
-- ============================================

-- Register current schema version
INSERT INTO schema_migrations (version, description)
VALUES ('2.17.0', 'Add agent chat tables (chat_sessions, chat_messages, agent_runs)')
ON CONFLICT DO NOTHING;

-- ============================================
-- VERIFICATION
-- ============================================

-- Display current schema version
SELECT 'Database schema V2 created successfully!' as result;
SELECT 'Current schema version: ' || version || ' (' || description || ')' as schema_info
FROM schema_migrations
ORDER BY applied_at DESC
LIMIT 1;

-- Summary of created tables
SELECT
    tablename,
    schemaname
FROM pg_tables
WHERE schemaname = 'public'
    AND tablename IN (
        'users',
        'mcp_oauth_clients', 'mcp_oauth_authorization_codes', 'mcp_oauth_consents', 'mcp_oauth_tokens',
        'companies', 'company_news', 'signals', 'scraper_runs', 'pending_signals', 'contacts', 'jobs',
        'company_tracking', 'job_tracking', 'contact_tracking',
        'sequences', 'outreach_messages', 'outreach_templates',
        'job_activities', 'contact_activities',
        'signup_applications', 'external_api_usage', 'user_tasks', 'interviews',
        'chat_sessions', 'chat_messages', 'agent_runs',
        'schema_migrations'
    )
ORDER BY tablename;
