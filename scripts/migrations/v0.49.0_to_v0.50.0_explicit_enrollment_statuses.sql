-- Migration: v0.49.0 to v0.50.0
-- Description: Add explicit enrollment statuses
--   - Add 'awaiting_response' status (replaces implicit ACTIVE with last_sent_at)
--   - Add 'engaged' status (replaces EXITED with is_engaged=TRUE)
--   - Add 'exhausted' status (replaces EXITED with is_engaged=FALSE)
--   - Remove implicit status determination

-- ============================================
-- 1. MIGRATE ACTIVE WITH last_sent_at TO AWAITING_RESPONSE
-- ============================================

-- Enrollments that have sent a message (last_sent_at IS NOT NULL) and are still active
-- are now explicitly AWAITING_RESPONSE instead of implicitly derived
UPDATE sequence_enrollments
SET status = 'awaiting_response'
WHERE status = 'active'
  AND last_sent_at IS NOT NULL;


-- ============================================
-- 2. MIGRATE EXITED TO ENGAGED OR EXHAUSTED
-- ============================================

-- Enrollments that exited with engagement (contact replied)
-- Use subquery to find engaged contacts
UPDATE sequence_enrollments se
SET status = 'engaged'
FROM company_sequences cs, contact_relationships cr
WHERE se.status = 'exited'
  AND cs.id = se.sequence_id
  AND cr.contact_id = se.contact_id
  AND cr.user_id = cs.user_id
  AND cr.is_engaged = TRUE;

-- Remaining exited enrollments (no response) become exhausted
UPDATE sequence_enrollments
SET status = 'exhausted'
WHERE status = 'exited';


-- ============================================
-- 3. UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.50.0', 'Explicit enrollment statuses: awaiting_response, engaged, exhausted');
