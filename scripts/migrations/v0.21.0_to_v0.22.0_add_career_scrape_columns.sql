-- Migration: v0.21.0 to v0.22.0
-- Description: Add career page scraping columns to companies table
-- Date: 2025-12-14

-- ============================================
-- ADD CAREER SCRAPE COLUMNS TO COMPANIES
-- ============================================

-- Job scrape status: tracks the state of career page scraping
-- Values: 'pending', 'processing', 'complete', 'complete_no_jobs', 'failed'
ALTER TABLE companies ADD COLUMN IF NOT EXISTS job_scrape_status VARCHAR(20) DEFAULT NULL;

-- Number of scrape attempts (for retry logic)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS job_scrape_attempts INT DEFAULT 0;

-- Timestamp of last scrape attempt
ALTER TABLE companies ADD COLUMN IF NOT EXISTS last_job_scrape_at TIMESTAMPTZ;

-- Index for efficient querying by scrape status
CREATE INDEX IF NOT EXISTS idx_companies_job_scrape_status ON companies(job_scrape_status);

-- ============================================
-- UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.22.0', 'Add career page scraping columns to companies table');

-- Verification
SELECT 'Migration v0.21.0 to v0.22.0 completed successfully' as result;
