-- Migration: v0.37.0 to v0.38.0
-- Description: Add hunt_in_progress column to user_companies for preventing simultaneous hunts
-- Date: 2026-01-04

-- Add hunt_in_progress flag to user_companies
ALTER TABLE user_companies
ADD COLUMN IF NOT EXISTS hunt_in_progress BOOLEAN NOT NULL DEFAULT FALSE;

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.38.0', 'Add hunt_in_progress column to user_companies for preventing simultaneous hunts');
