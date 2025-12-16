-- Migration: v0.24.0 to v0.25.0
-- Description: Simplify contact tracking statuses to 4-state model
--
-- Changes:
-- 1. Rename last_contact_date to last_activity_date
-- 2. Migrate status values:
--    - outreach_sent, in_conversation -> waiting_for_response
--    - responded -> needs_reply
--    - lead, not_interested -> researching
-- 3. Backfill last_activity_date to NOW() for all existing records

-- Rename column
ALTER TABLE user_contacts
RENAME COLUMN last_contact_date TO last_activity_date;

-- Backfill last_activity_date to NOW() for all existing records
UPDATE user_contacts
SET last_activity_date = NOW();

-- Migrate status values: outreach_sent, in_conversation -> waiting_for_response
UPDATE user_contacts
SET status = 'waiting_for_response'
WHERE status IN ('outreach_sent', 'in_conversation');

-- Migrate status values: responded -> needs_reply
UPDATE user_contacts
SET status = 'needs_reply'
WHERE status = 'responded';

-- Migrate status values: lead, not_interested -> researching
UPDATE user_contacts
SET status = 'researching'
WHERE status IN ('lead', 'not_interested');

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.25.0', 'Simplify contact tracking statuses to 4-state model');
