-- Migration: v0.14.0 to v0.15.0
-- Description: Rename preferences column to details, add profile fields support
-- Date: 2025-11-29

-- ============================================
-- RENAME PREFERENCES COLUMN TO DETAILS
-- ============================================

-- Rename the column
ALTER TABLE users RENAME COLUMN preferences TO details;

-- Drop old index and create new one with updated name
DROP INDEX IF EXISTS idx_users_preferences;
CREATE INDEX idx_users_details ON users USING gin(details);

-- ============================================
-- SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.15.0', 'Rename preferences to details, add profile fields support');
