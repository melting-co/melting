-- Migration: v2.15.0 to v2.16.0
-- Description: Add LinkedIn outreach tracking to contact_tracking table
-- Date: 2026-04-07
--
-- Changes:
-- 1. Add linkedin_outreach_status column (nullable VARCHAR(20))
-- 2. Add linkedin_connect_sent_at column (nullable TIMESTAMPTZ)

ALTER TABLE contact_tracking
ADD COLUMN IF NOT EXISTS linkedin_outreach_status VARCHAR(20),
ADD COLUMN IF NOT EXISTS linkedin_connect_sent_at TIMESTAMPTZ;

INSERT INTO schema_migrations (version, description, status)
VALUES ('2.16.0', 'v2.15.0_to_v2.16.0_add_linkedin_outreach.sql', 'completed')
ON CONFLICT DO NOTHING;
