-- Migration: v0.36.0 -> v0.37.0
-- Description: Add last_hunted_at column to user_companies for tracking hunt timestamps
-- Date: 2026-01-03

-- Add last_hunted_at column to track when user last ran hunt on a company
ALTER TABLE user_companies ADD COLUMN IF NOT EXISTS last_hunted_at TIMESTAMPTZ;

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.37.0', 'Add last_hunted_at column to user_companies for hunt timestamp tracking');
