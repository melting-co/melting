-- Migration: v0.6.0 to v0.7.0
-- Description: Add GCS storage columns for user resume and preferences GIN index
-- Date: 2025-11-24
--
-- This migration adds GCS (Google Cloud Storage) support for resume storage,
-- replacing the previous S3-based approach. GCS aligns with Gmail API (Phase 5).
--
-- Changes:
-- 1. Add resume_gcs_key column (GCS object name)
-- 2. Add resume_gcs_bucket column (bucket name)
-- 3. Add resume_size_bytes column (file size tracking)
-- 4. Add GIN index on preferences for efficient JSONB queries
-- 5. Add column comments for documentation

-- ============================================
-- ADD GCS RESUME COLUMNS
-- ============================================

-- GCS object key (e.g., users/123/resume_uuid.pdf)
ALTER TABLE users ADD COLUMN IF NOT EXISTS resume_gcs_key TEXT;

-- GCS bucket name (default to production bucket)
ALTER TABLE users ADD COLUMN IF NOT EXISTS resume_gcs_bucket TEXT DEFAULT 'melting-io-user-data';

-- File size in bytes for validation and display
ALTER TABLE users ADD COLUMN IF NOT EXISTS resume_size_bytes INTEGER;

-- ============================================
-- ADD PREFERENCES INDEX
-- ============================================

-- GIN index for efficient JSONB queries on preferences
CREATE INDEX IF NOT EXISTS idx_users_preferences ON users USING gin(preferences);

-- ============================================
-- COLUMN COMMENTS
-- ============================================

COMMENT ON COLUMN users.resume_gcs_key IS 'GCS object name (e.g., users/{user_id}/resume_{uuid}.pdf)';
COMMENT ON COLUMN users.resume_gcs_bucket IS 'GCS bucket name for resume storage';
COMMENT ON COLUMN users.resume_size_bytes IS 'Resume file size in bytes';
COMMENT ON COLUMN users.resume_text IS 'Extracted resume text for AI features (email personalization, job matching)';
COMMENT ON COLUMN users.preferences IS 'User preferences: job criteria, email settings, notifications (flexible JSONB schema)';

-- ============================================
-- UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.7.0', 'Add GCS storage columns for user resume and preferences GIN index');

-- ============================================
-- VERIFICATION
-- ============================================

-- Verify new columns exist
SELECT
    column_name,
    data_type,
    column_default
FROM information_schema.columns
WHERE table_name = 'users'
    AND column_name IN ('resume_gcs_key', 'resume_gcs_bucket', 'resume_size_bytes')
ORDER BY column_name;

-- Verify index exists
SELECT indexname
FROM pg_indexes
WHERE tablename = 'users' AND indexname = 'idx_users_preferences';

SELECT 'Migration v0.6.0 to v0.7.0 completed successfully!' as result;
