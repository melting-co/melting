-- Migration: v0.28.0 to v0.29.0
-- Description: Add partial index for scrape lock lookups
-- Date: 2024-12-24

-- ============================================
-- ADD PARTIAL INDEX FOR SCRAPE LOCK
-- ============================================

-- Partial index for efficiently finding companies with active scrape locks
-- Used by try_acquire_scrape_lock() to find and clear stale locks
CREATE INDEX IF NOT EXISTS idx_companies_scrape_lock
ON companies(scrape_started_at)
WHERE scrape_job_id IS NOT NULL;

-- ============================================
-- UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.29.0', 'Add partial index for scrape lock lookups');

-- Verification
SELECT 'Migration v0.28.0 to v0.29.0 completed successfully' as result;
