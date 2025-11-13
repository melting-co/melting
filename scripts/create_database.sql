-- Melting.io Database Schema
-- Creates all tables for the job search automation platform
-- Run this script to initialize a fresh database
--
-- Schema Version: v0.2.0
-- Last Updated: 2025-01-12
--
-- Version History:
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

    -- Scraper metadata
    scraper_config JSONB DEFAULT '{}'::JSONB,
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
    scraper_source VARCHAR(50),
    scraper_metadata JSONB DEFAULT '{}'::JSONB,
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

-- Indexes for jobs
CREATE INDEX idx_jobs_company_id ON jobs(company_id);
CREATE INDEX idx_jobs_is_active ON jobs(is_active) WHERE is_active = TRUE;
CREATE INDEX idx_jobs_title ON jobs(title);
CREATE INDEX idx_jobs_location ON jobs(location);
CREATE INDEX idx_jobs_role_type ON jobs(role_type);
CREATE INDEX idx_jobs_posted_date ON jobs(posted_date DESC);
CREATE INDEX idx_jobs_scraped_at ON jobs(scraped_at DESC);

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
-- SCHEMA VERSION REGISTRATION
-- ============================================

-- Register current schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.2.0', 'Add companies and jobs tables for job search infrastructure')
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
    AND tablename IN ('users', 'companies', 'jobs', 'schema_version')
ORDER BY tablename;
