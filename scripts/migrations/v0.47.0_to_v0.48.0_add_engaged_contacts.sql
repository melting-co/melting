-- Migration: v0.47.0 to v0.48.0
-- Description: Add engaged tracking to contact_relationships for response handling
--
-- When a contact responds to an outreach sequence:
-- 1. Enrollment status -> completed (exits sequence)
-- 2. Contact relationship -> is_engaged = True, engaged_at = now()
-- 3. Contact appears in new "Engaged" section on Pipeline tab

-- Add engaged tracking columns to contact_relationships
ALTER TABLE contact_relationships
ADD COLUMN IF NOT EXISTS is_engaged BOOLEAN DEFAULT FALSE,
ADD COLUMN IF NOT EXISTS engaged_at TIMESTAMPTZ;

-- Index for filtering engaged contacts (partial index for efficiency)
CREATE INDEX IF NOT EXISTS idx_contact_relationships_engaged
ON contact_relationships(user_id, is_engaged)
WHERE is_engaged = TRUE;

-- Migrate existing responded enrollments to engaged status
-- First, update all responded enrollments to completed
UPDATE sequence_enrollments
SET status = 'completed', completed_at = NOW()
WHERE status = 'responded';

-- Set is_engaged for contacts who had responded enrollments
-- We need to find contacts from sequences and mark their relationships as engaged
INSERT INTO contact_relationships (user_id, contact_id, is_engaged, engaged_at, created_at, updated_at)
SELECT DISTINCT s.user_id, e.contact_id, TRUE, NOW(), NOW(), NOW()
FROM sequence_enrollments e
JOIN company_sequences s ON e.sequence_id = s.id
WHERE e.status = 'completed'
  AND e.completed_at IS NOT NULL
  AND e.completed_at > NOW() - INTERVAL '7 days'  -- Only recent completions (likely responses)
ON CONFLICT (user_id, contact_id)
DO UPDATE SET
    is_engaged = TRUE,
    engaged_at = COALESCE(contact_relationships.engaged_at, NOW()),
    updated_at = NOW()
WHERE contact_relationships.is_engaged = FALSE;

-- Update sequence responded_count stats (decrement since we're moving to completed)
-- Note: This is a one-time migration, new responses will directly go to completed
UPDATE company_sequences cs
SET responded_count = 0,
    completed_count = completed_count + responded_count
WHERE responded_count > 0;

-- Register migration
INSERT INTO schema_version (version, description)
VALUES ('v0.48.0', 'Add engaged tracking to contact_relationships for response handling');
