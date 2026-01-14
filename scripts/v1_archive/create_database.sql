-- Melting Database Schema
-- Creates all tables for the job search automation platform
-- Run this script to initialize a fresh database
--
-- Schema Version: v0.50.0
-- Last Updated: 2025-01-08
--
-- Version History:
-- v0.50.0 - Explicit enrollment statuses: awaiting_response, engaged, exhausted (removes implicit status determination)
-- v0.49.0 - Sequence contact flow refactor: rename completed->exited, add final_response_window_days
-- v0.48.0 - Add engaged tracking to contact_relationships for response handling
-- v0.47.0 - Consolidate drafts: replace draft_subject/body/generated_at with draft_message_id FK in sequence_enrollments
-- v0.46.0 - Add attachments JSONB column to email_messages for resume and link attachments
-- v0.45.0 - Add contact_relationships table for user-specific contact metadata (notes, tags, etc.)
-- v0.44.0 - Consolidate contact tracking into sequence_enrollments, drop user_contacts table
-- v0.43.0 - Simplify applications form: replace text fields with multiple choice
-- v0.42.0 - Simplify contact tracking: remove status enum, use sequence enrollments as source of truth
-- v0.41.0 - Refactor users table: add name columns, rename profile to ai_profile, rename details to preferences
-- v0.40.0 - Add company pursuit feature tables (sequences, enrollments, job activities)
-- v0.39.0 - Add hunt_results table for persisting job and contact matches from hunt agent
-- v0.38.0 - Add hunt_in_progress column to user_companies for preventing simultaneous hunts
-- v0.37.0 - Add last_hunted_at column to user_companies for hunt timestamp tracking
-- v0.36.0 - Add user profile JSONB column for contact matching
-- v0.35.0 - Add company news discovery tables and columns
-- v0.34.0 - Add company research report columns for Claude web search
-- v0.33.0 - Normalize scraper_source values to standard set (greenhouse, lever, ashby, yc, dover, company_site)
-- v0.32.0 - Add enrichment_requested_by column to jobs table for tracking who triggered enrichment
-- v0.31.0 - Add job enrichment columns for individual job listing scraping
-- v0.30.0 - Cleanup company tracking: remove legacy fields, simplify job_board_urls to job_board_url, add contacts tracking fields
-- v0.29.0 - Add partial index for scrape lock lookups
-- v0.28.0 - Add scrape_job_id, job_scrape_error columns for async career scraping
-- v0.27.0 - Backfill sources field in daily_intelligence_reports companies JSONB
-- v0.26.0 - Add password reset token columns to users table
-- v0.25.0 - Simplify contact tracking statuses to 4-state model (researching, waiting_for_response, needs_reply, dead_lead)
-- v0.24.0 - Add handled column to email_messages for reply tracking
-- v0.23.0 - Add followup_count to user_contacts for inbox response monitoring
-- v0.22.0 - Add career page scraping columns to companies table
-- v0.21.0 - Drop enrichment_queue table (intelligence pipeline refactor)
-- v0.20.0 - Add daily intelligence pipeline tables (scraper_state, daily_intelligence_reports)
-- v0.19.0 - Add applications table for waitlist/invite system and temp_password_expires_at to users
-- v0.18.0 - Add user templates support with user_id, updated_at columns and preferences table
-- v0.17.0 - Add unified api_usage table for all external API tracking
-- v0.16.0 - Add is_admin column for admin functionality
-- v0.15.0 - Rename preferences to details, add profile fields support
-- v0.14.0 - Add email drafting support and contact fuzzy search (pg_trgm)
-- v0.13.0 - Add logo_url column to companies for external logo URLs
-- v0.12.0 - Add contacts_search_started_at, enriched_at, apollo_person_id for contact discovery
-- v0.11.0 - Add scrape_started_at for concurrency control during job scraping
-- v0.10.0 - Add agent conversations and messages tables for AI agents
-- v0.9.0 - Add company-level tracking with pipeline stages
-- v0.8.0 - Add messaging infrastructure with Gmail OAuth integration
-- v0.7.0 - Add GCS storage columns for user resume and preferences GIN index
-- v0.6.0 - Add Apollo.io API integration support with credit tracking
-- v0.5.0 - Add contacts table and user-entity relationship junction tables
-- v0.4.0 - Add Greenhouse scraping: job board URLs, external IDs, deduplication
-- v0.3.0 - Add scraping infrastructure: queue, notifications, domain tracking
-- v0.2.0 - Add companies and jobs tables for job search infrastructure
-- v0.1.0 - Initial schema with users table and authentication
--
-- NOTE: This file represents the CURRENT state of the database schema.
-- For production database upgrades, see scripts/migrations/ directory.
-- For test database setup, this file is run directly (not migrations).

-- ============================================
-- EXTENSIONS
-- ============================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- Fuzzy text matching for contact search

-- ============================================
-- SCHEMA VERSION TRACKING
-- ============================================

-- Schema version tracking table
CREATE TABLE IF NOT EXISTS schema_version (
    id SERIAL PRIMARY KEY,
    version VARCHAR(20) NOT NULL,
    applied_at TIMESTAMP DEFAULT NOW(),
    description TEXT
);

-- ============================================
-- USERS AND AUTHENTICATION
-- ============================================

-- Users table (single-tenant MVP, no organizations)
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,

    -- Account status
    is_active BOOLEAN DEFAULT TRUE,
    is_admin BOOLEAN DEFAULT FALSE,
    must_change_password BOOLEAN DEFAULT FALSE,
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP,

    -- User info (top-level for easy access)
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    linkedin_url TEXT,
    github_username VARCHAR(255),
    phone_number VARCHAR(50),

    -- Resume data (GCS storage for alignment with Gmail API)
    resume_text TEXT,                      -- Extracted text for AI features
    resume_gcs_key TEXT,                   -- GCS object name (e.g., users/{user_id}/resume_{uuid}.pdf)
    resume_gcs_bucket TEXT DEFAULT 'melting-io-user-data',  -- GCS bucket name
    resume_size_bytes INTEGER,             -- File size in bytes
    resume_file_url TEXT,                  -- Legacy S3 URL (deprecated, kept for migration)
    resume_file_name VARCHAR(255),         -- Original filename
    resume_uploaded_at TIMESTAMP,

    -- User preferences (job search and email preferences)
    preferences JSONB DEFAULT '{}'::JSONB,
    -- Structure: { "job": { "titles": [], "locations": [], "salaryMin": ... },
    --              "email": { "tone": "...", "signature": "..." } }

    -- AI-generated profile for matching (from resume + preferences)
    ai_profile JSONB DEFAULT NULL,
    -- Structure: UserProfile model (summary, function, seniority, skills, goals, passions, values, ...)

    -- Gmail OAuth (encrypted tokens)
    gmail_access_token_encrypted BYTEA,
    gmail_refresh_token_encrypted BYTEA,
    gmail_token_expires_at TIMESTAMP,
    gmail_email VARCHAR(255),
    gmail_connected_at TIMESTAMP,

    -- Temporary password for invite flow (NULL = normal user, set = needs profile completion)
    temp_password_expires_at TIMESTAMP,

    -- Password reset tokens (self-service password reset)
    password_reset_token_hash VARCHAR(64),
    password_reset_token_expires_at TIMESTAMP,

    -- Job enrichment stats
    jobs_enriched INTEGER DEFAULT 0,

    -- Notification preferences (for pursuit feature)
    notification_prefs JSONB DEFAULT '{"draft_digest": true}',

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    last_login TIMESTAMP
);

-- ============================================
-- INDEXES
-- ============================================

-- Users indexes
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_active ON users(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_users_first_name ON users(first_name);
CREATE INDEX idx_users_last_name ON users(last_name);
CREATE INDEX idx_users_preferences ON users USING gin(preferences);
CREATE INDEX idx_users_password_reset_token ON users(password_reset_token_hash)
    WHERE password_reset_token_hash IS NOT NULL;
CREATE INDEX idx_users_ai_profile_function ON users ((ai_profile->>'function'));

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

-- Trigger for users table
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- COMPANIES AND JOBS
-- ============================================

-- Companies table
CREATE TABLE companies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    website TEXT,
    career_page_url TEXT,

    -- Logo
    logo_url TEXT,
    logo_s3_key TEXT,

    -- Company details
    description TEXT,
    industry VARCHAR(100),
    company_size VARCHAR(50),
    location VARCHAR(255),

    -- Domain and job board
    domain VARCHAR(255),
    job_board_url VARCHAR(500),  -- ATS URL (e.g., https://jobs.ashbyhq.com/company)

    -- Career page scraping
    scrape_started_at TIMESTAMP,  -- For concurrency control during scraping
    job_scrape_status VARCHAR(20) DEFAULT NULL,  -- 'pending', 'processing', 'complete', 'complete_no_jobs', 'failed'
    job_scrape_attempts INT DEFAULT 0,
    last_job_scrape_at TIMESTAMPTZ,
    scrape_job_id TEXT,  -- ID of queued scrape job (if any)
    job_scrape_error TEXT,  -- Error message from last failed scrape

    -- Contacts search tracking (mirrors jobs pattern)
    contacts_search_started_at TIMESTAMP,  -- For concurrency control during contact search
    contacts_search_status VARCHAR(50),  -- 'queued', 'complete', 'failed'
    last_contacts_search_at TIMESTAMPTZ,
    contacts_search_error TEXT,

    -- Apollo.io enrichment data
    apollo_organization_id VARCHAR(255),
    revenue BIGINT,  -- Annual revenue in USD
    funding_stage VARCHAR(100),  -- Series A, B, C, etc.
    funding_total BIGINT,  -- Total funding raised in USD
    phone VARCHAR(50),
    technologies JSONB DEFAULT '[]'::JSONB,
    enriched_at TIMESTAMP,

    -- Company research report (Claude web search)
    research_report JSONB,                   -- Structured report sections
    research_report_generated_at TIMESTAMPTZ,  -- For 7-day freshness check
    research_status VARCHAR(20) DEFAULT NULL,  -- 'generating', 'completed', 'failed'

    -- News/blog discovery
    news_status VARCHAR(20) DEFAULT NULL,    -- 'processing', 'completed', 'failed'
    news_last_updated_at TIMESTAMPTZ,
    news_error TEXT,
    blog_url TEXT,                           -- Discovered blog URL
    news_requested_by_user_id UUID,          -- User who initiated news discovery (for LLM billing)

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Contacts table
CREATE TABLE contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Basic contact info
    first_name VARCHAR(255) NOT NULL,
    last_name VARCHAR(255) NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(50),

    -- Professional info
    title VARCHAR(255),  -- Job title (e.g., "Senior Engineering Manager")
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,  -- Nullable - contact may leave company
    linkedin_url TEXT,

    -- Contact source and metadata
    source VARCHAR(50),  -- "apollo", "linkedin", "manual", "referral"
    source_metadata JSONB DEFAULT '{}'::JSONB,  -- LinkedIn profile data, etc.
    apollo_person_id VARCHAR(255),  -- Apollo's person ID for enrichment lookup
    enriched_at TIMESTAMP,  -- NULL = basic info only, set = has email/phone from enrichment

    -- Additional info
    location VARCHAR(255),
    bio TEXT,
    notes TEXT,  -- Internal notes about the contact

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Jobs table
CREATE TABLE jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Core job data
    title VARCHAR(500) NOT NULL,
    location VARCHAR(255),
    role_type VARCHAR(100),
    seniority_level VARCHAR(50),
    employment_type VARCHAR(50),
    remote_policy VARCHAR(50),

    -- Salary (optional)
    salary_min INTEGER,
    salary_max INTEGER,
    salary_currency VARCHAR(3) DEFAULT 'USD',

    -- Job content (in DB for search - stored temporarily until S3 migration)
    description TEXT,
    requirements TEXT,
    benefits TEXT,

    -- Raw scraper data (temporary TEXT storage, will move to S3)
    raw_html_temp TEXT,
    markdown_temp TEXT,

    -- S3 storage keys (nullable for now, populate when S3 is integrated)
    raw_html_s3_key TEXT,
    markdown_s3_key TEXT,

    -- Application info
    application_url TEXT NOT NULL,
    posted_date TIMESTAMP,

    -- Scraper metadata
    scraper_source VARCHAR(50),  -- greenhouse, lever, ashby, yc, dover, company_site
    external_id VARCHAR(255),  -- External job ID from source platform
    scraper_metadata JSONB DEFAULT '{}'::JSONB,
    raw_data JSONB,  -- Full scraper response for debugging
    scraped_at TIMESTAMP DEFAULT NOW(),

    -- Job lifecycle status
    is_active BOOLEAN DEFAULT TRUE,
    deactivated_at TIMESTAMP,

    -- Job enrichment (individual job detail scraping)
    job_details JSONB,                  -- Structured extraction results from LLM
    job_details_scraped_at TIMESTAMP,   -- When the job details were scraped/enriched
    enrichment_status VARCHAR(20),      -- null | 'in_progress' | 'completed' | 'failed'
    enrichment_started_at TIMESTAMP,    -- When enrichment was queued (for timeout detection)
    enrichment_requested_by UUID REFERENCES users(id) ON DELETE SET NULL,  -- User who triggered enrichment
    enrichment_error TEXT,              -- Error message if enrichment failed

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Unique constraint: prevent duplicate jobs
    CONSTRAINT unique_job_per_company UNIQUE (company_id, application_url)
);

-- User-Company relationships (junction table) - Company-level tracking
CREATE TABLE user_companies (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Pipeline status: researching → outreach_started → in_conversation → interviewing → offer/rejected/paused
    status VARCHAR(50) DEFAULT 'researching',
    notes TEXT,

    -- Jobs the user is interested in at this company
    interested_job_ids JSONB DEFAULT '[]'::JSONB,

    -- Priority for sorting/filtering (low, medium, high)
    priority VARCHAR(20) DEFAULT 'medium',

    -- Stage transition timestamps (for analytics)
    outreach_started_at TIMESTAMP,
    in_conversation_at TIMESTAMP,
    interviewing_at TIMESTAMP,
    closed_at TIMESTAMP,

    -- Hunt feature timestamp (when user last ran hunt for this company)
    last_hunted_at TIMESTAMPTZ,

    -- Hunt in progress flag (prevents simultaneous hunts for same company)
    hunt_in_progress BOOLEAN NOT NULL DEFAULT FALSE,

    -- Pursuit feature tracking
    pursuit_active BOOLEAN DEFAULT FALSE,
    pursuit_started_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    PRIMARY KEY (user_id, company_id)
);

-- User-Job relationships (junction table)
CREATE TABLE user_jobs (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- Relationship metadata
    status VARCHAR(50) DEFAULT 'interested',  -- "interested", "applied", "interviewing", "rejected", "offer", "not_interested"
    applied_at TIMESTAMP,  -- When user applied (nullable)
    notes TEXT,

    -- Pipeline tracking fields (pursuit feature)
    interview_date TIMESTAMPTZ,
    offer_details JSONB,
    rejection_reason TEXT,
    priority VARCHAR(20) DEFAULT 'medium',

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    PRIMARY KEY (user_id, job_id)
);

-- Indexes for companies
CREATE INDEX idx_companies_name ON companies(name);
CREATE INDEX idx_companies_website ON companies(website);
CREATE INDEX idx_companies_domain ON companies(domain);
CREATE INDEX idx_companies_apollo_org_id ON companies(apollo_organization_id);
CREATE INDEX idx_companies_enriched_at ON companies(enriched_at);
CREATE INDEX idx_companies_job_scrape_status ON companies(job_scrape_status);
CREATE INDEX idx_companies_scrape_lock ON companies(scrape_started_at) WHERE scrape_job_id IS NOT NULL;
CREATE INDEX idx_companies_contacts_search_status ON companies(contacts_search_status) WHERE contacts_search_status IS NOT NULL;

-- Indexes for jobs
CREATE INDEX idx_jobs_company_id ON jobs(company_id);
CREATE INDEX idx_jobs_is_active ON jobs(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_jobs_title ON jobs(title);
CREATE INDEX idx_jobs_location ON jobs(location);
CREATE INDEX idx_jobs_role_type ON jobs(role_type);
CREATE INDEX idx_jobs_posted_date ON jobs(posted_date DESC);
CREATE INDEX idx_jobs_scraped_at ON jobs(scraped_at DESC);
CREATE UNIQUE INDEX idx_jobs_external_id_scraper_source ON jobs(external_id, scraper_source) WHERE external_id IS NOT NULL;
CREATE INDEX idx_jobs_company_scraper_source ON jobs(company_id, scraper_source);
CREATE INDEX idx_jobs_enrichment_status ON jobs(enrichment_status) WHERE enrichment_status IS NOT NULL;
CREATE INDEX idx_jobs_enrichment_started ON jobs(enrichment_started_at) WHERE enrichment_status = 'in_progress';

-- Full-text search indexes
CREATE INDEX idx_jobs_title_fts ON jobs USING gin(to_tsvector('english', title));
CREATE INDEX idx_jobs_description_fts ON jobs USING gin(to_tsvector('english', COALESCE(description, '')));

-- Indexes for contacts
CREATE INDEX idx_contacts_email ON contacts(email);
CREATE INDEX idx_contacts_company_id ON contacts(company_id);
CREATE INDEX idx_contacts_name ON contacts(first_name, last_name);
CREATE INDEX idx_contacts_source ON contacts(source);
CREATE INDEX idx_contacts_linkedin ON contacts(linkedin_url);
CREATE INDEX idx_contacts_apollo_person_id ON contacts(apollo_person_id);
CREATE INDEX idx_contacts_enriched_at ON contacts(enriched_at);

-- Full-text search on contact name
CREATE INDEX idx_contacts_name_fts ON contacts USING gin(
    to_tsvector('english', first_name || ' ' || last_name)
);

-- Trigram indexes for fuzzy contact search (typo tolerance)
CREATE INDEX idx_contacts_name_trgm ON contacts
    USING gin ((first_name || ' ' || last_name) gin_trgm_ops);
CREATE INDEX idx_contacts_title_trgm ON contacts
    USING gin (title gin_trgm_ops);
CREATE INDEX idx_contacts_location_trgm ON contacts
    USING gin (location gin_trgm_ops);

-- Indexes for user_companies
CREATE INDEX idx_user_companies_user_id ON user_companies(user_id);
CREATE INDEX idx_user_companies_status ON user_companies(status);
CREATE INDEX idx_user_companies_created ON user_companies(created_at DESC);
CREATE INDEX idx_user_companies_user_status ON user_companies(user_id, status);
CREATE INDEX idx_user_companies_user_priority ON user_companies(user_id, priority);

-- Indexes for user_jobs
CREATE INDEX idx_user_jobs_user_id ON user_jobs(user_id);
CREATE INDEX idx_user_jobs_status ON user_jobs(status);
CREATE INDEX idx_user_jobs_applied_at ON user_jobs(applied_at DESC);
CREATE INDEX idx_user_jobs_created ON user_jobs(created_at DESC);

-- Update trigger for companies
CREATE TRIGGER update_companies_updated_at
    BEFORE UPDATE ON companies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for jobs
CREATE TRIGGER update_jobs_updated_at
    BEFORE UPDATE ON jobs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for contacts
CREATE TRIGGER update_contacts_updated_at
    BEFORE UPDATE ON contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for user_companies
CREATE TRIGGER update_user_companies_updated_at
    BEFORE UPDATE ON user_companies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for user_jobs
CREATE TRIGGER update_user_jobs_updated_at
    BEFORE UPDATE ON user_jobs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for user_contacts
CREATE TRIGGER update_user_contacts_updated_at
    BEFORE UPDATE ON user_contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- SCRAPING INFRASTRUCTURE
-- ============================================

-- Scraping queue table (track pending/in-progress scraping jobs)
CREATE TABLE scraping_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Queue metadata
    priority INTEGER NOT NULL,  -- 1=urgent (user waiting), 2=refresh (stale), 3=batch (scheduled)
    status VARCHAR(50) DEFAULT 'pending',  -- pending, in_progress, completed, failed

    -- Results (populated after scraping completes)
    jobs_found INTEGER,
    scraper_used VARCHAR(50),  -- greenhouse, lever, ashby, generic (set after completion)
    error_message TEXT,

    -- Retry logic
    attempts INTEGER DEFAULT 0,
    max_attempts INTEGER DEFAULT 3,
    next_retry_at TIMESTAMP,

    -- Timing
    queued_at TIMESTAMP DEFAULT NOW(),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for scraping queue
CREATE INDEX idx_scraping_queue_status ON scraping_queue(status);
CREATE INDEX idx_scraping_queue_priority ON scraping_queue(priority);
CREATE INDEX idx_scraping_queue_company ON scraping_queue(company_id);
CREATE INDEX idx_scraping_queue_status_priority ON scraping_queue(status, priority);

-- Update trigger for scraping_queue
CREATE TRIGGER update_scraping_queue_updated_at
    BEFORE UPDATE ON scraping_queue
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- APOLLO.IO API INTEGRATION
-- ============================================

-- Track Apollo API credit consumption for monitoring and quota enforcement
CREATE TABLE apollo_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- What operation consumed credits
    operation_type VARCHAR(50) NOT NULL,  -- 'enrich_organization', 'enrich_person', 'get_job_postings', etc.
    credits_used INTEGER NOT NULL,  -- Number of credits consumed (usually 1, up to 10 for bulk)

    -- Who performed the operation (for per-user quota tracking)
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,  -- Nullable - keep history even if user deleted

    -- What resource was affected (for observability)
    resource_type VARCHAR(50),  -- 'company', 'contact', 'job'
    resource_id UUID,  -- ID of the company/contact/job

    -- Additional context for debugging and analysis
    request_metadata JSONB DEFAULT '{}'::JSONB,  -- Domain, person name, filters used, etc.

    -- Timestamp for monthly quota calculations
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for apollo_usage
CREATE INDEX idx_apollo_usage_created_at ON apollo_usage(created_at);
CREATE INDEX idx_apollo_usage_user_id ON apollo_usage(user_id);
CREATE INDEX idx_apollo_usage_operation ON apollo_usage(operation_type);
CREATE INDEX idx_apollo_usage_user_month ON apollo_usage(user_id, created_at);
CREATE INDEX idx_apollo_usage_resource ON apollo_usage(resource_type, resource_id);

-- ============================================
-- UNIFIED API USAGE (All External APIs)
-- ============================================
-- Consolidates tracking for all external APIs:
-- - Apollo (credits, monthly quota)
-- - Gmail (calls, no quota)
-- - OpenAI (tokens, daily quota)

CREATE TABLE api_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    service_type VARCHAR(50) NOT NULL,  -- 'apollo', 'gmail', 'openai'
    operation_type VARCHAR(100) NOT NULL,  -- 'enrich_organization', 'send_email', 'chat_completion'
    units_used INTEGER DEFAULT 1,  -- credits for Apollo, calls for Gmail, tokens for OpenAI
    resource_type VARCHAR(50),  -- 'company', 'contact', 'email', 'conversation'
    resource_id VARCHAR(255),  -- ID of the resource operated on
    request_metadata JSONB DEFAULT '{}',  -- model, prompt_tokens, completion_tokens, etc.
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for api_usage
-- For user+service queries with time filtering (used for monthly/daily aggregations)
CREATE INDEX idx_api_usage_user_service_created ON api_usage(user_id, service_type, created_at);

-- For operation breakdowns
CREATE INDEX idx_api_usage_service_operation ON api_usage(service_type, operation_type);

-- For admin queries (all users by service)
CREATE INDEX idx_api_usage_service_created ON api_usage(service_type, created_at);

-- For user queries (get all usage for a user)
CREATE INDEX idx_api_usage_user_created ON api_usage(user_id, created_at DESC);

-- ============================================
-- NOTIFICATIONS
-- ============================================

-- Notifications table
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Notification content
    type VARCHAR(50) NOT NULL,  -- scraping_complete, job_alert, etc.
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,

    -- Related entities
    company_id UUID REFERENCES companies(id),
    job_id UUID REFERENCES jobs(id),

    -- Metadata (JSONB for flexibility)
    metadata JSONB DEFAULT '{}'::JSONB,

    -- Status
    is_read BOOLEAN DEFAULT FALSE,
    read_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for notifications
CREATE INDEX idx_notifications_user_id ON notifications(user_id);
CREATE INDEX idx_notifications_user_unread ON notifications(user_id, is_read) WHERE is_read = FALSE;
CREATE INDEX idx_notifications_type ON notifications(type);
CREATE INDEX idx_notifications_created ON notifications(created_at DESC);

-- ============================================
-- APPLICATIONS (Waitlist/Invite System)
-- ============================================

-- Applications table for user signup requests
CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    linkedin_url VARCHAR(500),
    -- Multiple choice fields (required)
    job_search_stage VARCHAR(50) NOT NULL CHECK (job_search_stage IN ('actively_interviewing', 'casually_looking', 'starting_soon', 'just_exploring')),
    urgency VARCHAR(50) NOT NULL CHECK (urgency IN ('asap', 'within_3_months', 'just_exploring')),
    current_status VARCHAR(50) NOT NULL CHECK (current_status IN ('employed', 'unemployed', 'freelancing', 'student')),
    -- Optional text fields
    referral_source TEXT,
    additional_info TEXT,
    -- Application status
    status VARCHAR(50) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'waitlisted')),
    reviewed_at TIMESTAMP,
    reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    admin_notes TEXT,
    ip_address VARCHAR(45),  -- IPv4 or IPv6, for fraud detection
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Indexes for applications
CREATE INDEX idx_applications_email ON applications(email);
CREATE INDEX idx_applications_status ON applications(status);
CREATE INDEX idx_applications_ip_address ON applications(ip_address);
CREATE INDEX idx_applications_created_at ON applications(created_at DESC);

-- ============================================
-- MESSAGING INFRASTRUCTURE
-- ============================================

-- Email messages table
CREATE TABLE email_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,

    -- Email content
    from_email VARCHAR(255) NOT NULL,
    to_email VARCHAR(255) NOT NULL,
    to_name VARCHAR(255),  -- Recipient display name
    subject TEXT NOT NULL,
    body_text TEXT NOT NULL,

    -- Gmail tracking
    gmail_message_id VARCHAR(255),
    gmail_thread_id VARCHAR(255),

    -- Status and type
    direction VARCHAR(10) NOT NULL,  -- 'sent' or 'received'
    status VARCHAR(20) DEFAULT 'sent',  -- 'draft', 'sent', 'failed'
    message_type VARCHAR(50),  -- 'cold_outreach', 'followup', 'thank_you'
    handled BOOLEAN DEFAULT FALSE,  -- For received messages: TRUE when user has replied

    -- Template tracking
    template_id VARCHAR(50),

    -- Attachments (resume files, links)
    -- Structure: {"resume": {"gcs_key": "...", "filename": "...", ...}, "links": [{"url": "...", "label": "..."}]}
    attachments JSONB DEFAULT NULL,

    -- Timestamps
    sent_at TIMESTAMP,
    received_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Email templates table (supports both system and user-created templates)
CREATE TABLE email_templates (
    id VARCHAR(50) PRIMARY KEY,  -- 'cold_outreach' for system, UUID string for user templates
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,  -- NULL = system template, set = user template
    name VARCHAR(255) NOT NULL,
    description TEXT,
    subject_template TEXT NOT NULL,
    body_template TEXT NOT NULL,
    category VARCHAR(50),  -- 'outreach', 'followup', 'thank_you', 'general'
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- User template preferences (favorites and hidden system templates)
CREATE TABLE user_template_preferences (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    template_id VARCHAR(50) NOT NULL REFERENCES email_templates(id) ON DELETE CASCADE,
    is_favorite BOOLEAN DEFAULT FALSE,
    is_hidden BOOLEAN DEFAULT FALSE,  -- for hiding system templates from user's view
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (user_id, template_id)
);

-- Indexes for email_messages
CREATE INDEX idx_email_messages_user_id ON email_messages(user_id);
CREATE INDEX idx_email_messages_contact_id ON email_messages(contact_id);
CREATE INDEX idx_email_messages_company_id ON email_messages(company_id);
CREATE INDEX idx_email_messages_gmail_thread ON email_messages(gmail_thread_id);
CREATE INDEX idx_email_messages_gmail_message ON email_messages(gmail_message_id);
CREATE INDEX idx_email_messages_direction ON email_messages(user_id, direction);
CREATE INDEX idx_email_messages_created ON email_messages(created_at DESC);
CREATE INDEX idx_email_messages_type ON email_messages(message_type);
CREATE INDEX idx_email_messages_draft_lookup ON email_messages(user_id, company_id, contact_id, status)
    WHERE status = 'draft';

-- Indexes for email_templates
CREATE INDEX idx_email_templates_category ON email_templates(category);
CREATE INDEX idx_email_templates_active ON email_templates(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_email_templates_user_id ON email_templates(user_id);
-- Unique constraint: user can't have duplicate template names (system templates have user_id = NULL)
CREATE UNIQUE INDEX idx_email_templates_user_name ON email_templates(user_id, name) WHERE user_id IS NOT NULL;

-- Indexes for user_template_preferences
CREATE INDEX idx_user_template_preferences_user_id ON user_template_preferences(user_id);

-- Update trigger for email_messages
CREATE TRIGGER update_email_messages_updated_at
    BEFORE UPDATE ON email_messages
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Insert default email templates
INSERT INTO email_templates (id, name, description, subject_template, body_template, category)
VALUES
    (
        'cold_outreach',
        'Cold Outreach',
        'Initial outreach email to a new contact',
        'Connecting with you from {{company.name}}',
        'Hi {{contact.first_name}},

I came across your profile and was impressed by your work at {{company.name}}.

I''m {{user.name}}, and I''m currently exploring opportunities in the industry. I''d love to connect and learn more about your experience.

Would you be open to a brief conversation?

Best regards,
{{user.name}}',
        'outreach'
    ),
    (
        'follow_up_1',
        'First Follow-up',
        'First follow-up after initial outreach (7 days)',
        'Following up - {{user.name}}',
        'Hi {{contact.first_name}},

I wanted to follow up on my previous email. I understand you''re busy, but I''d really appreciate the chance to connect.

Would you have 15 minutes for a quick call this week?

Thanks,
{{user.name}}',
        'followup'
    ),
    (
        'follow_up_2',
        'Second Follow-up',
        'Second follow-up after first follow-up (14 days)',
        'Quick follow-up',
        'Hi {{contact.first_name}},

Just wanted to reach out one more time. If now isn''t a good time, I completely understand.

Feel free to reach out whenever works for you.

Best,
{{user.name}}',
        'followup'
    ),
    (
        'thank_you',
        'Thank You',
        'Thank you email after a conversation',
        'Thank you for your time',
        'Hi {{contact.first_name}},

Thank you so much for taking the time to speak with me today. I really enjoyed our conversation and learning more about {{company.name}}.

I''m very excited about the opportunity and look forward to staying in touch.

Best regards,
{{user.name}}',
        'thank_you'
    );

-- ============================================
-- AGENT CONVERSATIONS
-- ============================================

-- Agent Conversations table
CREATE TABLE agent_conversations (
    id TEXT PRIMARY KEY,                    -- ULID format: cnv_01HXY...
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,  -- Context entity (nullable)
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    agent_type TEXT NOT NULL,               -- 'company_expert', 'lead_gen', etc.
    title TEXT,                             -- Auto-generated or user-set
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'
);

-- Agent Messages table
CREATE TABLE agent_messages (
    id SERIAL PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES agent_conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,                     -- 'user', 'assistant', 'tool', 'system'
    content TEXT NOT NULL,
    sequence_number INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'             -- Stores tool_calls, tool_call_id, name
);

-- Indexes for agent_conversations
CREATE INDEX idx_agent_conversations_user_id ON agent_conversations(user_id);
CREATE INDEX idx_agent_conversations_company_id ON agent_conversations(company_id);
CREATE INDEX idx_agent_conversations_agent_type ON agent_conversations(agent_type);
CREATE INDEX idx_agent_conversations_updated ON agent_conversations(updated_at DESC);

-- Indexes for agent_messages
CREATE INDEX idx_agent_messages_conversation_id ON agent_messages(conversation_id);
CREATE INDEX idx_agent_messages_sequence ON agent_messages(conversation_id, sequence_number DESC);

-- Update trigger for agent_conversations
CREATE TRIGGER update_agent_conversations_updated_at
    BEFORE UPDATE ON agent_conversations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- HUNT RESULTS
-- ============================================

-- Hunt Results table: Persists job and contact matches from hunt agent
-- Enables results to survive page refresh and supports follow-up conversations
CREATE TABLE hunt_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Match results (JSONB arrays)
    -- job_matches: [{"job_id": "uuid", "title": "...", "reason": "..."}]
    -- contact_matches: [{"contact_id": "uuid", "name": "...", "title": "...", "reason": "..."}]
    job_matches JSONB NOT NULL DEFAULT '[]',
    contact_matches JSONB NOT NULL DEFAULT '[]',

    -- Link to conversation (set on first follow-up)
    conversation_id TEXT REFERENCES agent_conversations(id) ON DELETE SET NULL,

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- One active hunt result per user per company
    UNIQUE(user_id, company_id)
);

-- Index for fast lookups
CREATE INDEX idx_hunt_results_user_company ON hunt_results(user_id, company_id);

-- Update trigger for hunt_results
CREATE TRIGGER update_hunt_results_updated_at
    BEFORE UPDATE ON hunt_results
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- COMPANY PURSUIT FEATURE
-- ============================================

-- Company sequences: One sequence per user+company for outreach workflows
CREATE TABLE company_sequences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Sequence definition
    name VARCHAR(255) DEFAULT 'Outreach Sequence',
    template_type VARCHAR(50) DEFAULT 'standard_outreach',
    -- 'standard_outreach', 'warm_introduction', 'post_application', 'reconnection', 'custom'

    status VARCHAR(20) DEFAULT 'draft',
    -- 'draft', 'active', 'paused', 'completed'

    personalization_level VARCHAR(20) DEFAULT 'light',
    -- 'full', 'light', 'templates_only'

    -- Steps stored as JSONB array
    -- [{"step_number": 1, "delay_days": 0, "email_type": "initial", "use_personalization": true}, ...]
    steps JSONB NOT NULL DEFAULT '[]',

    -- Denormalized stats for quick access
    enrolled_count INT DEFAULT 0,
    completed_count INT DEFAULT 0,
    responded_count INT DEFAULT 0,
    pending_draft_count INT DEFAULT 0,

    -- Final response window: days to wait after last step before marking as exhausted
    final_response_window_days INT DEFAULT 7,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- One sequence per user per company
    UNIQUE(user_id, company_id)
);

CREATE INDEX idx_company_sequences_user ON company_sequences(user_id);
CREATE INDEX idx_company_sequences_company ON company_sequences(company_id);
CREATE INDEX idx_company_sequences_status ON company_sequences(status) WHERE status = 'active';

-- Update trigger for company_sequences
CREATE TRIGGER update_company_sequences_updated_at
    BEFORE UPDATE ON company_sequences
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();


-- Sequence enrollments: Contacts enrolled in a sequence
CREATE TABLE sequence_enrollments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sequence_id UUID NOT NULL REFERENCES company_sequences(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- Progress tracking
    current_step INT DEFAULT 1,
    status VARCHAR(20) DEFAULT 'active',
    -- Status values:
    --   'active' - Ready for draft generation
    --   'draft_pending' - Draft ready for review
    --   'awaiting_response' - Sent, waiting for reply
    --   'paused' - User paused
    --   'engaged' - Contact replied
    --   'exhausted' - No response, sequence completed
    --   'bounced' - Email bounced
    --   'error' - Generation error

    -- Draft reference (points to email_messages table, all draft content lives there)
    draft_message_id UUID REFERENCES email_messages(id) ON DELETE SET NULL,

    -- Original subject (for Re: threading in follow-ups)
    original_subject TEXT,

    -- Context tracking (what was used to generate)
    context_used JSONB,
    hooks_used JSONB,

    -- Timing
    enrolled_at TIMESTAMPTZ DEFAULT NOW(),
    next_step_at TIMESTAMPTZ,
    last_sent_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,

    -- Error tracking
    error_message TEXT,
    error_count INT DEFAULT 0,

    -- Prevent duplicate enrollments
    UNIQUE(sequence_id, contact_id)
);

CREATE INDEX idx_sequence_enrollments_sequence ON sequence_enrollments(sequence_id);
CREATE INDEX idx_sequence_enrollments_contact ON sequence_enrollments(contact_id);
CREATE INDEX idx_sequence_enrollments_status ON sequence_enrollments(status);
CREATE INDEX idx_sequence_enrollments_next_step ON sequence_enrollments(next_step_at)
    WHERE status = 'active' AND next_step_at IS NOT NULL AND draft_message_id IS NULL;
CREATE INDEX idx_sequence_enrollments_drafts ON sequence_enrollments(sequence_id)
    WHERE draft_message_id IS NOT NULL;
CREATE INDEX idx_sequence_enrollments_draft_message ON sequence_enrollments(draft_message_id)
    WHERE draft_message_id IS NOT NULL;


-- Contact relationships: User-specific contact metadata (notes, tags, etc.)
-- This is separate from sequence_enrollments which tracks outreach workflow state.
-- Relationship data persists across all sequences for a contact.
CREATE TABLE contact_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- Relationship metadata
    notes TEXT,
    tags TEXT[] DEFAULT '{}',  -- e.g., ['warm intro', 'met at conference']
    how_we_met TEXT,
    can_refer_me BOOLEAN DEFAULT FALSE,
    is_starred BOOLEAN DEFAULT FALSE,

    -- Engaged tracking (set when contact responds to outreach sequence)
    is_engaged BOOLEAN DEFAULT FALSE,
    engaged_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- One relationship per user per contact
    UNIQUE(user_id, contact_id)
);

CREATE INDEX idx_contact_relationships_user_id ON contact_relationships(user_id);
CREATE INDEX idx_contact_relationships_contact_id ON contact_relationships(contact_id);
CREATE INDEX idx_contact_relationships_starred ON contact_relationships(user_id, is_starred)
    WHERE is_starred = TRUE;
CREATE INDEX idx_contact_relationships_can_refer ON contact_relationships(user_id, can_refer_me)
    WHERE can_refer_me = TRUE;
CREATE INDEX idx_contact_relationships_engaged ON contact_relationships(user_id, is_engaged)
    WHERE is_engaged = TRUE;

CREATE TRIGGER update_contact_relationships_updated_at
    BEFORE UPDATE ON contact_relationships
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();


-- Job activities: Activity timeline for jobs
CREATE TABLE job_activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- Activity type
    activity_type VARCHAR(50) NOT NULL,
    -- 'status_change', 'applied', 'interview_scheduled', 'interview_completed',
    -- 'offer_received', 'rejected', 'note_added', 'follow_up_sent', 'added_from_hunt'

    -- Flexible details
    details JSONB,
    -- For status_change: {"from": "interested", "to": "applied"}
    -- For interview_scheduled: {"datetime": "...", "type": "phone", "with": "..."}
    -- For note_added: {"note": "..."}

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_job_activities_user_job ON job_activities(user_id, job_id);
CREATE INDEX idx_job_activities_job ON job_activities(job_id);
CREATE INDEX idx_job_activities_created ON job_activities(created_at DESC);


-- ============================================
-- CELERY TABLES (PostgreSQL as broker)
-- ============================================

-- Celery task metadata (automatically created by Celery, but we define for clarity)
CREATE TABLE IF NOT EXISTS celery_taskmeta (
    id SERIAL PRIMARY KEY,
    task_id VARCHAR(255) UNIQUE NOT NULL,
    status VARCHAR(50),
    result BYTEA,
    date_done TIMESTAMP,
    traceback TEXT
);

CREATE TABLE IF NOT EXISTS celery_tasksetmeta (
    id SERIAL PRIMARY KEY,
    taskset_id VARCHAR(255) UNIQUE NOT NULL,
    result BYTEA,
    date_done TIMESTAMP
);

-- Indexes for Celery tables
CREATE INDEX idx_celery_taskmeta_task_id ON celery_taskmeta(task_id);
CREATE INDEX idx_celery_tasksetmeta_taskset_id ON celery_tasksetmeta(taskset_id);

-- ============================================
-- DAILY INTELLIGENCE PIPELINE
-- ============================================

-- Scraper state: Track last successful run time for incremental scraping
CREATE TABLE scraper_state (
    scraper_name VARCHAR(100) PRIMARY KEY,

    -- Last successful run
    last_successful_run_at TIMESTAMP,

    -- Stats from last run
    items_processed INT DEFAULT 0,
    items_queued INT DEFAULT 0,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Insert initial state for startups_gallery scraper
INSERT INTO scraper_state (scraper_name, last_successful_run_at, items_processed)
VALUES ('startups_gallery', NOW() - INTERVAL '1 day', 0);

-- Daily intelligence reports: Daily summary for dashboard
CREATE TABLE daily_intelligence_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Report metadata
    report_date DATE NOT NULL UNIQUE,

    -- Stats
    companies_scraped INT NOT NULL DEFAULT 0,
    companies_matched INT NOT NULL DEFAULT 0,
    companies_enriched INT NOT NULL DEFAULT 0,
    jobs_discovered INT NOT NULL DEFAULT 0,

    -- Data
    companies JSONB DEFAULT '[]',

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for daily_intelligence_reports
CREATE INDEX idx_daily_intelligence_reports_date ON daily_intelligence_reports(report_date DESC);

-- Update trigger for scraper_state
CREATE TRIGGER update_scraper_state_updated_at
    BEFORE UPDATE ON scraper_state
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for daily_intelligence_reports
CREATE TRIGGER update_daily_intelligence_reports_updated_at
    BEFORE UPDATE ON daily_intelligence_reports
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- COMPANY NEWS DISCOVERY
-- ============================================

-- Company news articles discovered from blog/news pages
CREATE TABLE company_news (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    published_date DATE,
    summary TEXT,              -- LLM-generated summary (~200 chars)
    summary_raw TEXT,          -- First 500 chars fallback if LLM fails
    discovered_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(company_id, url)    -- Prevent duplicate articles
);

-- Index for fetching news by company
CREATE INDEX idx_company_news_company ON company_news(company_id);

-- Index for ordering by date within company
CREATE INDEX idx_company_news_date ON company_news(company_id, published_date DESC);

-- News discovery failures for admin tracking
CREATE TABLE news_discovery_failures (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    domain TEXT NOT NULL,
    error_reason TEXT,  -- 'no_blog_found', 'crawl_failed', 'no_articles'
    attempted_paths TEXT[],  -- Paths we tried during discovery
    created_at TIMESTAMPTZ DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,  -- Admin marks as resolved after fixing

    UNIQUE(company_id)  -- One failure record per company
);

-- Index for admin dashboard queries (unresolved failures)
CREATE INDEX idx_news_discovery_failures_unresolved
ON news_discovery_failures(created_at DESC)
WHERE resolved_at IS NULL;

-- ============================================
-- SCHEMA VERSION REGISTRATION
-- ============================================

-- Register current schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.48.0', 'Add engaged tracking to contact_relationships for response handling')
ON CONFLICT DO NOTHING;

-- ============================================
-- VERIFICATION
-- ============================================

-- Display current schema version
SELECT 'Database schema created successfully!' as result;
SELECT 'Current schema version: ' || version || ' (' || description || ')' as schema_info
FROM schema_version
ORDER BY applied_at DESC
LIMIT 1;

-- Summary of created tables
SELECT
    tablename,
    schemaname
FROM pg_tables
WHERE schemaname = 'public'
    AND tablename IN ('users', 'companies', 'contacts', 'jobs', 'user_companies', 'user_jobs', 'scraping_queue', 'apollo_usage', 'api_usage', 'notifications', 'applications', 'email_messages', 'email_templates', 'agent_conversations', 'agent_messages', 'scraper_state', 'daily_intelligence_reports', 'company_news', 'news_discovery_failures', 'hunt_results', 'company_sequences', 'sequence_enrollments', 'contact_relationships', 'job_activities', 'schema_version')
ORDER BY tablename;
