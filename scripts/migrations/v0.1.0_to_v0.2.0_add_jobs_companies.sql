-- Migration: v0.1.0 to v0.2.0
-- Description: Add companies and jobs tables for job search infrastructure
-- Date: 2025-01-12

-- ============================================
-- COMPANIES TABLE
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

-- ============================================
-- JOBS TABLE
-- ============================================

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

-- ============================================
-- INDEXES
-- ============================================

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

-- ============================================
-- TRIGGERS
-- ============================================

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
-- SCHEMA VERSION UPDATE
-- ============================================

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.2.0', 'Add companies and jobs tables for job search infrastructure');
