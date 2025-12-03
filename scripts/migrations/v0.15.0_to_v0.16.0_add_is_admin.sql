-- Migration: v0.15.0 to v0.16.0
-- Description: Add is_admin column for admin functionality
-- Date: 2025-12-02

-- ============================================
-- ADD ADMIN FLAG TO USERS TABLE
-- ============================================

-- Add is_admin column (defaults to false for all existing users)
ALTER TABLE users ADD COLUMN IF NOT EXISTS is_admin BOOLEAN DEFAULT FALSE;

-- Add must_change_password if it doesn't exist (for admin password reset feature)
ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN DEFAULT FALSE;

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.16.0', 'Add is_admin column for admin functionality');

-- ============================================
-- VERIFICATION
-- ============================================

SELECT 'Migration v0.15.0 to v0.16.0 complete!' as result;
