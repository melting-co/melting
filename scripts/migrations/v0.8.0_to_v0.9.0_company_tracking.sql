-- Migration: v0.8.0 to v0.9.0
-- Description: Add company-level tracking with pipeline stages
-- Date: 2025-11-24

-- ============================================
-- COMPANY TRACKING ENHANCEMENTS
-- ============================================

-- Add interested_job_ids to track which jobs the user cares about at this company
ALTER TABLE user_companies
    ADD COLUMN IF NOT EXISTS interested_job_ids JSONB DEFAULT '[]'::JSONB;

-- Add priority for sorting/filtering
ALTER TABLE user_companies
    ADD COLUMN IF NOT EXISTS priority VARCHAR(20) DEFAULT 'medium';

-- Add stage transition timestamps for analytics
ALTER TABLE user_companies
    ADD COLUMN IF NOT EXISTS outreach_started_at TIMESTAMP;

ALTER TABLE user_companies
    ADD COLUMN IF NOT EXISTS in_conversation_at TIMESTAMP;

ALTER TABLE user_companies
    ADD COLUMN IF NOT EXISTS interviewing_at TIMESTAMP;

ALTER TABLE user_companies
    ADD COLUMN IF NOT EXISTS closed_at TIMESTAMP;

-- ============================================
-- DATA MIGRATION: Update old status values
-- ============================================

-- Migrate 'interested' to 'researching' (new default)
UPDATE user_companies SET status = 'researching' WHERE status = 'interested';

-- Migrate 'not_interested' to 'paused'
UPDATE user_companies SET status = 'paused' WHERE status = 'not_interested';

-- Change default status to 'researching'
ALTER TABLE user_companies
    ALTER COLUMN status SET DEFAULT 'researching';

-- ============================================
-- INDEXES
-- ============================================

-- Composite index for pipeline queries (user + status)
CREATE INDEX IF NOT EXISTS idx_user_companies_user_status
    ON user_companies(user_id, status);

-- Composite index for priority filtering
CREATE INDEX IF NOT EXISTS idx_user_companies_user_priority
    ON user_companies(user_id, priority);

-- ============================================
-- SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.9.0', 'Add company-level tracking with pipeline stages')
ON CONFLICT DO NOTHING;
