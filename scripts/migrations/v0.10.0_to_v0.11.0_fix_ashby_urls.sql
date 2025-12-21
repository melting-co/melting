-- Migration: v0.10.0 to v0.11.0
-- Description: Fix Ashby job URLs that are missing the company slug
-- The bug was that company_slug wasn't being injected into individual jobs during scraping
-- This results in URLs like: https://jobs.ashbyhq.com//UUID instead of https://jobs.ashbyhq.com/company-slug/UUID

-- Fix Ashby URLs by extracting the company slug from the job_board_urls JSONB field
-- and inserting it into the application_url

UPDATE jobs j
SET application_url = REPLACE(
    j.application_url,
    'https://jobs.ashbyhq.com//',
    'https://jobs.ashbyhq.com/' ||
    -- Extract slug from the ashby URL in job_board_urls (e.g., 'https://jobs.ashbyhq.com/suno' -> 'suno')
    COALESCE(
        REGEXP_REPLACE(
            c.job_board_urls->>'ashby',
            '^https://jobs\.ashbyhq\.com/([^/]+).*$',
            '\1'
        ),
        ''
    ) || '/'
)
FROM companies c
WHERE j.company_id = c.id
  AND j.application_url LIKE 'https://jobs.ashbyhq.com//%'
  AND c.job_board_urls->>'ashby' IS NOT NULL;

-- Report how many were fixed
DO $$
DECLARE
    remaining_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO remaining_count
    FROM jobs
    WHERE application_url LIKE 'https://jobs.ashbyhq.com//%';

    RAISE NOTICE 'Remaining jobs with broken Ashby URLs: %', remaining_count;
END $$;
