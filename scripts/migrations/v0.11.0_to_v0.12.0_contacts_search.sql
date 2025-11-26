-- Migration: v0.11.0 to v0.12.0
-- Description: Add contacts_search_started_at, enriched_at, apollo_person_id for contact discovery
-- Date: 2025-11-25

-- Add contacts_search_started_at column to companies table
-- Used to prevent duplicate concurrent Apollo searches for the same company
ALTER TABLE companies ADD COLUMN IF NOT EXISTS contacts_search_started_at TIMESTAMP;

-- Add apollo_person_id to contacts table
-- Apollo's person ID from search results, used for enrichment lookup
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS apollo_person_id VARCHAR(255);

-- Add enriched_at to contacts table
-- NULL = basic info only (from search), set = has email/phone (from enrichment)
ALTER TABLE contacts ADD COLUMN IF NOT EXISTS enriched_at TIMESTAMP;

-- Create indexes for new columns
CREATE INDEX IF NOT EXISTS idx_contacts_apollo_person_id ON contacts(apollo_person_id);
CREATE INDEX IF NOT EXISTS idx_contacts_enriched_at ON contacts(enriched_at);

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.12.0', 'Add contacts_search_started_at, enriched_at, apollo_person_id for contact discovery');
