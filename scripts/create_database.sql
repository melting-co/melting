-- Melting.io Database Schema
-- Creates all tables for the job search automation platform
-- Run this script to initialize a fresh database
--
-- Schema Version: v0.4.0
-- Last Updated: 2025-01-14
--
-- Version History:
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
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP,

    -- Resume data (S3 URLs stored here, text for search)
    resume_text TEXT,
    resume_file_url TEXT,  -- S3 URL: s3://melting-resumes/users/{user_id}/resume.pdf
    resume_file_name VARCHAR(255),
    resume_uploaded_at TIMESTAMP,

    -- Preferences (JSONB for flexibility)
    skills JSONB DEFAULT '[]'::JSONB,
    preferences JSONB DEFAULT '{}'::JSONB,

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

    -- S3 storage (for future use)
    logo_s3_key TEXT,

    -- Company details
    description TEXT,
    industry VARCHAR(100),
    company_size VARCHAR(50),
    location VARCHAR(255),

    -- Domain and scraping metadata
    domain VARCHAR(255),
    job_board_urls JSONB DEFAULT '{}'::JSONB,  -- Greenhouse, Lever, Ashby URLs
    scraper_config JSONB DEFAULT '{}'::JSONB,
    scraper_last_error TEXT,
    last_scraped_at TIMESTAMP,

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
    scraper_source VARCHAR(50),  -- greenhouse, lever, ashby, generic
    external_id VARCHAR(255),  -- External job ID from source platform
    scraper_metadata JSONB DEFAULT '{}'::JSONB,
    raw_data JSONB,  -- Full scraper response for debugging
    scraped_at TIMESTAMP DEFAULT NOW(),

    -- Job lifecycle status
    is_active BOOLEAN DEFAULT TRUE,
    deactivated_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Unique constraint: prevent duplicate jobs
    CONSTRAINT unique_job_per_company UNIQUE (company_id, application_url)
);

-- Indexes for companies
CREATE INDEX idx_companies_name ON companies(name);
CREATE INDEX idx_companies_website ON companies(website);
CREATE INDEX idx_companies_domain ON companies(domain);
CREATE INDEX idx_companies_last_scraped ON companies(last_scraped_at);
CREATE INDEX idx_companies_job_board_urls_gin ON companies USING GIN (job_board_urls);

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

-- Full-text search indexes
CREATE INDEX idx_jobs_title_fts ON jobs USING gin(to_tsvector('english', title));
CREATE INDEX idx_jobs_description_fts ON jobs USING gin(to_tsvector('english', COALESCE(description, '')));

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
-- SCHEMA VERSION REGISTRATION
-- ============================================

-- Register current schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.4.0', 'Add Greenhouse scraping: job board URLs, external IDs, deduplication')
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
    AND tablename IN ('users', 'companies', 'jobs', 'scraping_queue', 'notifications', 'schema_version')
ORDER BY tablename;
