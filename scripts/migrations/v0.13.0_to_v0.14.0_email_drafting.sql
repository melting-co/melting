-- Migration: v0.13.0 -> v0.14.0
-- Description: Add email drafting support and contact fuzzy search
-- Date: 2025-11-28

-- ============================================
-- ENABLE PG_TRGM EXTENSION
-- ============================================

CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- ============================================
-- ADD TRIGRAM INDEXES TO CONTACTS
-- ============================================

-- Trigram index on full name for fuzzy name search
CREATE INDEX IF NOT EXISTS idx_contacts_name_trgm ON contacts
    USING gin ((first_name || ' ' || last_name) gin_trgm_ops);

-- Trigram index on title for fuzzy title search
CREATE INDEX IF NOT EXISTS idx_contacts_title_trgm ON contacts
    USING gin (title gin_trgm_ops);

-- Trigram index on location for fuzzy location search
CREATE INDEX IF NOT EXISTS idx_contacts_location_trgm ON contacts
    USING gin (location gin_trgm_ops);

-- ============================================
-- UPDATE EMAIL_MESSAGES FOR DRAFT SUPPORT
-- ============================================

-- Add to_name column for recipient's display name
ALTER TABLE email_messages ADD COLUMN IF NOT EXISTS to_name VARCHAR(255);

-- Add message_type column (cold_outreach, followup, thank_you)
ALTER TABLE email_messages ADD COLUMN IF NOT EXISTS message_type VARCHAR(50);

-- Add index for filtering by message_type
CREATE INDEX IF NOT EXISTS idx_email_messages_type ON email_messages(message_type);

-- Add index for draft lookup (user + company + contact + status)
CREATE INDEX IF NOT EXISTS idx_email_messages_draft_lookup
    ON email_messages(user_id, company_id, contact_id, status)
    WHERE status = 'draft';

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.14.0', 'Add email drafting support and contact fuzzy search');
