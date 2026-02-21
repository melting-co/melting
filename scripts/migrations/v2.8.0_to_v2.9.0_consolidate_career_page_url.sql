-- Migration: v2.8.0 to v2.9.0
-- Description: Consolidate job_board_url into career_page_url
-- Date: 2026-02-21
--
-- Previously, ATS URLs (e.g., job-boards.greenhouse.io/company) were stored
-- in job_board_url while company career pages (e.g., company.com/careers) were
-- in career_page_url. The scraper treats both the same way — it detects the
-- URL type at runtime. Merge into a single field, preferring the ATS URL
-- since it's the faster path (pure HTTP, no browser needed).

-- Merge: prefer job_board_url (ATS) over career_page_url (generic)
UPDATE companies
SET career_page_url = job_board_url
WHERE job_board_url IS NOT NULL;

-- Drop the redundant column
ALTER TABLE companies DROP COLUMN job_board_url;

-- Update schema version
UPDATE schema_version SET version = '2.9.0', updated_at = NOW();
