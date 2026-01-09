-- Migration: v0.48.0 to v0.49.0
-- Description: Sequence contact flow refactor
--   - Rename enrollment status 'completed' -> 'exited'
--   - Remove 'responded' status (was dead code)
--   - Add final_response_window_days to company_sequences
--
-- Related plan: plans/sequences/sequence_contact_flow_refactor.md

-- ============================================
-- 1. ADD FINAL RESPONSE WINDOW TO SEQUENCES
-- ============================================

-- Add configurable final response window (days to wait after last step before marking exhausted)
ALTER TABLE company_sequences
ADD COLUMN IF NOT EXISTS final_response_window_days INTEGER DEFAULT 7;

COMMENT ON COLUMN company_sequences.final_response_window_days IS
    'Days to wait for a response after sending the final step before marking contact as exhausted';


-- ============================================
-- 2. RENAME ENROLLMENT STATUS VALUES
-- ============================================

-- Rename 'completed' to 'exited' for clearer semantics
-- 'exited' means contact left the sequence (either exhausted all steps or replied)
-- The is_engaged flag on contact_relationships differentiates the two outcomes
UPDATE sequence_enrollments
SET status = 'exited'
WHERE status = 'completed';

-- Note: 'responded' status was never used in the codebase (dead code)
-- Any rows with this status (shouldn't exist) will be migrated to 'exited'
UPDATE sequence_enrollments
SET status = 'exited'
WHERE status = 'responded';


-- ============================================
-- 3. UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.49.0', 'Sequence contact flow refactor: rename completed->exited, add final_response_window_days');
