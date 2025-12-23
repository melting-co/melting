-- Migration: v0.27.0 -> v0.28.0
-- Description: Add columns for async scrape job tracking
-- Date: 2024-12-21

-- Add columns to companies table for job queue integration
ALTER TABLE companies ADD COLUMN IF NOT EXISTS scrape_job_id TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS job_scrape_error TEXT;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS last_job_scrape_at TIMESTAMPTZ;

-- Index for finding companies with pending scrape jobs
CREATE INDEX IF NOT EXISTS idx_companies_scrape_job_id ON companies(scrape_job_id) WHERE scrape_job_id IS NOT NULL;

-- Update schema version
COMMENT ON SCHEMA public IS 'Melting database schema v0.28.0';
