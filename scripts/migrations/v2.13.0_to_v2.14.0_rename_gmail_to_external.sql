-- Migration: v2.13.0 → v2.14.0
-- Rename Gmail-specific columns to generic external_* names
-- for multi-channel outreach support.

BEGIN;

-- outreach_messages: rename gmail columns
ALTER TABLE outreach_messages RENAME COLUMN gmail_message_id TO external_message_id;
ALTER TABLE outreach_messages RENAME COLUMN gmail_thread_id TO external_thread_id;

-- Drop the Gmail-specific index and recreate with new name
DROP INDEX IF EXISTS idx_outreach_messages_gmail_thread;
CREATE INDEX idx_outreach_messages_external_thread ON outreach_messages(external_thread_id)
    WHERE external_thread_id IS NOT NULL;

-- contact_tracking: drop gmail_thread_ids (derived from messages table now)
ALTER TABLE contact_tracking DROP COLUMN IF EXISTS gmail_thread_ids;

-- Register migration
INSERT INTO schema_migrations (version, description)
VALUES ('2.14.0', 'Rename gmail columns to external for multi-channel support')
ON CONFLICT DO NOTHING;

COMMIT;
