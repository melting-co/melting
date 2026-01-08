-- Migration: v0.45.0 to v0.46.0
-- Description: Add attachments JSONB column to email_messages for resume and link attachments
-- Date: 2026-01-07

-- Add attachments column to email_messages table
-- Structure: {"resume": {"gcs_key": "...", "filename": "...", "content_type": "...", "size_bytes": N}, "links": [{"url": "...", "label": "..."}]}
ALTER TABLE email_messages
ADD COLUMN IF NOT EXISTS attachments JSONB DEFAULT NULL;

-- Add comment explaining the column structure
COMMENT ON COLUMN email_messages.attachments IS 'Attachment metadata: resume file info and/or links to include in email';
