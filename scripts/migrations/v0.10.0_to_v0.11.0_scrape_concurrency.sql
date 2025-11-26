-- Migration: v0.10.0 to v0.11.0
-- Description: Add scrape_started_at for concurrency control during job scraping
-- Date: 2025-11-25

-- Add scrape_started_at column to companies table
-- Used to prevent duplicate concurrent scrapes of the same company
ALTER TABLE companies ADD COLUMN IF NOT EXISTS scrape_started_at TIMESTAMP;

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.11.0', 'Add scrape_started_at for concurrency control during job scraping');
