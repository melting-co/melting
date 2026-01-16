-- Migration: v2.0.0 to v2.1.0
-- Description: Allow terminal enrollment statuses (responded, converted, etc.) without sequence_id
--
-- Problem: When contacts exit a sequence (respond, complete, etc.), we were clearing
-- enrollment_status to NULL, causing them to disappear from the Outreach tab.
--
-- Fix: Modify constraint to allow enrollment_status without sequence_id for terminal states.

-- Drop the old constraint
ALTER TABLE contact_tracking DROP CONSTRAINT IF EXISTS enrollment_requires_sequence;

-- Add new constraint:
-- - If actively enrolled (sequence_id NOT NULL), must have enrollment_status
-- - enrollment_status can be set without sequence_id (for terminal statuses like 'responded')
ALTER TABLE contact_tracking ADD CONSTRAINT enrollment_requires_sequence CHECK (
    sequence_id IS NULL
    OR (sequence_id IS NOT NULL AND enrollment_status IS NOT NULL)
);

-- Add comment explaining the constraint
COMMENT ON CONSTRAINT enrollment_requires_sequence ON contact_tracking IS
    'Active enrollments (sequence_id set) require a status. Terminal statuses (responded, converted) allowed without sequence_id.';
