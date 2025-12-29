-- Migration: v0.31.0 to v0.32.0
-- Description: Add enrichment_requested_by column to jobs table
--
-- This column tracks which user triggered job enrichment.
-- Previously user_id was passed through the scraper service webhook,
-- but the scraper doesn't use this value - it's purely passthrough.
-- Now we store it in the jobs table when enrichment is queued.

-- Add column to track who requested enrichment
ALTER TABLE jobs
ADD COLUMN IF NOT EXISTS enrichment_requested_by UUID REFERENCES users(id) ON DELETE SET NULL;

-- Add comment for documentation
COMMENT ON COLUMN jobs.enrichment_requested_by IS 'User who triggered enrichment (for LLM quota tracking)';

-- Register migration
INSERT INTO schema_version (version, description)
VALUES ('v0.32.0', 'Add enrichment_requested_by column to jobs table')
ON CONFLICT DO NOTHING;
