-- Migration: v0.4.0 to v0.5.0
-- Description: Add contacts table and user-entity relationship junction tables
-- Date: 2025-01-19
--
-- Changes:
-- 1. Add contacts table for storing contact information
-- 2. Add user_companies junction table for tracking user interest in companies
-- 3. Add user_jobs junction table for tracking job applications
-- 4. Add user_contacts junction table for tracking contact outreach
--
-- Run this migration to upgrade from v0.4.0 to v0.5.0

-- ============================================
-- CONTACTS TABLE
-- ============================================

-- Store contact information for networking and lead generation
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
    source_metadata JSONB DEFAULT '{}'::JSONB,  -- Apollo person ID, LinkedIn profile data, etc.

    -- Additional info
    location VARCHAR(255),
    bio TEXT,
    notes TEXT,  -- Internal notes about the contact

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for contacts
CREATE INDEX idx_contacts_email ON contacts(email);
CREATE INDEX idx_contacts_company_id ON contacts(company_id);
CREATE INDEX idx_contacts_name ON contacts(first_name, last_name);
CREATE INDEX idx_contacts_source ON contacts(source);
CREATE INDEX idx_contacts_linkedin ON contacts(linkedin_url);

-- Full-text search on name
CREATE INDEX idx_contacts_name_fts ON contacts USING gin(
    to_tsvector('english', first_name || ' ' || last_name)
);

-- Update trigger for contacts
CREATE TRIGGER update_contacts_updated_at
    BEFORE UPDATE ON contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- USER-COMPANY RELATIONSHIPS
-- ============================================

-- Track user interest in companies without duplicating company data
CREATE TABLE user_companies (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Relationship metadata
    status VARCHAR(50) DEFAULT 'interested',  -- "interested", "researching", "not_interested"
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    PRIMARY KEY (user_id, company_id)
);

-- Indexes for user_companies
CREATE INDEX idx_user_companies_user_id ON user_companies(user_id);
CREATE INDEX idx_user_companies_status ON user_companies(status);
CREATE INDEX idx_user_companies_created ON user_companies(created_at DESC);

-- Update trigger for user_companies
CREATE TRIGGER update_user_companies_updated_at
    BEFORE UPDATE ON user_companies
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- USER-JOB RELATIONSHIPS
-- ============================================

-- Track job applications and interest throughout the job search pipeline
CREATE TABLE user_jobs (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- Relationship metadata
    status VARCHAR(50) DEFAULT 'interested',  -- "interested", "applied", "interviewing", "rejected", "offer", "not_interested"
    applied_at TIMESTAMP,  -- When user applied (nullable)
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    PRIMARY KEY (user_id, job_id)
);

-- Indexes for user_jobs
CREATE INDEX idx_user_jobs_user_id ON user_jobs(user_id);
CREATE INDEX idx_user_jobs_status ON user_jobs(status);
CREATE INDEX idx_user_jobs_applied_at ON user_jobs(applied_at DESC);
CREATE INDEX idx_user_jobs_created ON user_jobs(created_at DESC);

-- Update trigger for user_jobs
CREATE TRIGGER update_user_jobs_updated_at
    BEFORE UPDATE ON user_jobs
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- USER-CONTACT RELATIONSHIPS
-- ============================================

-- Track contact relationships and outreach progress
CREATE TABLE user_contacts (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- Relationship metadata
    status VARCHAR(50) DEFAULT 'researching',  -- "researching", "outreach_sent", "responded", "lead", "not_interested"
    last_contact_date TIMESTAMP,  -- When they last reached out
    next_followup_date TIMESTAMP,  -- Planned next followup
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    PRIMARY KEY (user_id, contact_id)
);

-- Indexes for user_contacts
CREATE INDEX idx_user_contacts_user_id ON user_contacts(user_id);
CREATE INDEX idx_user_contacts_status ON user_contacts(status);
CREATE INDEX idx_user_contacts_last_contact ON user_contacts(last_contact_date DESC);
CREATE INDEX idx_user_contacts_next_followup ON user_contacts(next_followup_date) WHERE next_followup_date IS NOT NULL;
CREATE INDEX idx_user_contacts_created ON user_contacts(created_at DESC);

-- Update trigger for user_contacts
CREATE TRIGGER update_user_contacts_updated_at
    BEFORE UPDATE ON user_contacts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

-- Record this migration
INSERT INTO schema_version (version, description)
VALUES ('v0.5.0', 'Add contacts table and user-entity relationship junction tables');
