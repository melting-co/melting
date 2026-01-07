-- Migration: v0.41.0 to v0.42.0
-- Description: Simplify contact tracking - remove status enum, use sequence enrollments as source of truth
--
-- Changes:
-- 1. Remove status column from user_contacts (sequences handle workflow state)
-- 2. Remove followup_count column (sequences track current_step)
-- 3. Remove next_followup_date column (sequences track next_step_at)
-- 4. Add last_response_at column to track when contact responded
-- 5. Update indexes

-- Add last_response_at column
ALTER TABLE user_contacts ADD COLUMN IF NOT EXISTS last_response_at TIMESTAMP;

-- Drop indexes that reference columns we're removing
DROP INDEX IF EXISTS idx_user_contacts_status;
DROP INDEX IF EXISTS idx_user_contacts_next_followup;

-- Remove columns (do this after dropping indexes)
ALTER TABLE user_contacts DROP COLUMN IF EXISTS status;
ALTER TABLE user_contacts DROP COLUMN IF EXISTS followup_count;
ALTER TABLE user_contacts DROP COLUMN IF EXISTS next_followup_date;

-- Add index for last_response_at queries
CREATE INDEX IF NOT EXISTS idx_user_contacts_last_response ON user_contacts(last_response_at DESC) WHERE last_response_at IS NOT NULL;
