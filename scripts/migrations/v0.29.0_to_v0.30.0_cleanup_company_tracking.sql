-- Migration: v0.29.0 to v0.30.0
-- Description: Cleanup company tracking fields
--   - Remove legacy fields: last_scraped_at, scraper_config, scraper_last_error
--   - Simplify job_board_urls (JSONB) to job_board_url (VARCHAR)
--   - Add contacts tracking fields: contacts_search_status, last_contacts_search_at, contacts_search_error

-- ============================================
-- 1. Remove legacy/redundant fields
-- ============================================

ALTER TABLE companies DROP COLUMN IF EXISTS last_scraped_at;
ALTER TABLE companies DROP COLUMN IF EXISTS scraper_config;
ALTER TABLE companies DROP COLUMN IF EXISTS scraper_last_error;

-- Drop old indexes
DROP INDEX IF EXISTS idx_companies_last_scraped;
DROP INDEX IF EXISTS idx_companies_job_board_urls_gin;

-- ============================================
-- 2. Convert job_board_urls (JSONB) to job_board_url (VARCHAR)
-- ============================================

-- Add new column
ALTER TABLE companies ADD COLUMN IF NOT EXISTS job_board_url VARCHAR(500);

-- Migrate data: extract first URL value from JSONB
UPDATE companies
SET job_board_url = (
    SELECT value
    FROM jsonb_each_text(job_board_urls)
    LIMIT 1
)
WHERE job_board_urls IS NOT NULL AND job_board_urls != '{}'::jsonb;

-- Drop old column
ALTER TABLE companies DROP COLUMN IF EXISTS job_board_urls;

-- ============================================
-- 3. Add contacts tracking fields
-- ============================================

ALTER TABLE companies ADD COLUMN IF NOT EXISTS contacts_search_status VARCHAR(50);
ALTER TABLE companies ADD COLUMN IF NOT EXISTS last_contacts_search_at TIMESTAMPTZ;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS contacts_search_error TEXT;

-- Add index for contacts search status queries
CREATE INDEX IF NOT EXISTS idx_companies_contacts_search_status
ON companies(contacts_search_status) WHERE contacts_search_status IS NOT NULL;

-- ============================================
-- 4. Update schema version
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.30.0', 'Cleanup company tracking: remove legacy fields, simplify job_board_urls to job_board_url, add contacts tracking fields');
