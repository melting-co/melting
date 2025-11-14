-- Migration: v0.3.0 to v0.4.0
-- Description: Add Greenhouse scraping support with job board URLs and external job IDs
-- Date: 2025-01-14

-- ============================================
-- COMPANIES TABLE UPDATES
-- ============================================

-- Add JSONB column for job board URLs (Greenhouse, Lever, Ashby, careers pages)
ALTER TABLE companies ADD COLUMN IF NOT EXISTS job_board_urls JSONB DEFAULT '{}'::JSONB;

-- Create GIN index for efficient JSONB queries
CREATE INDEX IF NOT EXISTS idx_companies_job_board_urls_gin ON companies USING GIN (job_board_urls);

-- Add comments
COMMENT ON COLUMN companies.job_board_urls IS 'JSONB object with job board URLs: {"greenhouse": "https://...", "lever": "https://...", "ashby": "https://...", "careers_page": "https://..."}';

-- ============================================
-- JOBS TABLE UPDATES
-- ============================================

-- Add external_id for deduplication (Greenhouse job ID, Lever job ID, etc.)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS external_id VARCHAR(255);

-- Add raw_data for storing full scraper response (debugging/reprocessing)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS raw_data JSONB;

-- Create unique index to prevent duplicate jobs from same source
-- This ensures we never scrape the same job twice from the same board
CREATE UNIQUE INDEX IF NOT EXISTS idx_jobs_external_id_scraper_source
    ON jobs(external_id, scraper_source)
    WHERE external_id IS NOT NULL;

-- Create index for queries by company and scraper source
CREATE INDEX IF NOT EXISTS idx_jobs_company_scraper_source ON jobs(company_id, scraper_source);

-- Add comments
COMMENT ON COLUMN jobs.external_id IS 'External job ID from source platform (e.g., Greenhouse job ID "12345")';
COMMENT ON COLUMN jobs.raw_data IS 'Raw JSON data from source platform (for debugging/reprocessing)';

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

-- Register new schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.4.0', 'Add Greenhouse scraping: job board URLs, external IDs, deduplication');

-- ============================================
-- VERIFICATION
-- ============================================

-- Display migration result
SELECT 'Migration v0.3.0 → v0.4.0 completed successfully!' as result;

-- Verify new columns exist
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_name IN ('companies', 'jobs')
    AND column_name IN ('job_board_urls', 'external_id', 'raw_data')
ORDER BY table_name, column_name;
