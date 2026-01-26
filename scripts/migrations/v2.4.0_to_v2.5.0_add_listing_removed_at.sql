-- Migration: v2.4.0 to v2.5.0
-- Description: Add listing_removed_at to jobs for tracking removed listings
--
-- This field tracks when a job listing disappeared from the career page.
-- Jobs tracked by users are preserved with this timestamp set.
-- Jobs not tracked by any user are deleted when listing is removed.

-- Add listing_removed_at column to jobs table
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS listing_removed_at TIMESTAMPTZ;

-- Add index for querying removed listings
CREATE INDEX IF NOT EXISTS idx_jobs_listing_removed_at ON jobs(listing_removed_at)
    WHERE listing_removed_at IS NOT NULL;

-- Record migration
INSERT INTO schema_migrations (version, description)
VALUES ('v2.5.0', 'Add listing_removed_at to jobs for tracking removed listings')
ON CONFLICT (version) DO NOTHING;
