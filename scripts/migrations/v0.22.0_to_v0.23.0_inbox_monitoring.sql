-- Migration: v0.22.0 to v0.23.0
-- Description: Add followup_count to user_contacts for inbox response monitoring
-- Date: 2025-12-16

-- Add followup_count column to track follow-up attempts per contact
-- Resets to 0 when contact responds, increments when user sends follow-up
-- Contact becomes dead_lead after 3 follow-ups with no response
ALTER TABLE user_contacts ADD COLUMN IF NOT EXISTS followup_count INTEGER DEFAULT 0;

-- Note: "dead_lead" status is added to VALID_CONTACT_TRACKING_STATUSES in code
-- The status column is VARCHAR(50) which accepts any string value
