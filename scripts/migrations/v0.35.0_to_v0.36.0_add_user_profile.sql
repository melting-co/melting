-- Migration: v0.35.0 to v0.36.0
-- Description: Add profile JSONB column to users table for contact matching
-- Date: 2026-01-01

-- Add profile column to users table
ALTER TABLE users
ADD COLUMN IF NOT EXISTS profile JSONB DEFAULT NULL;

-- Index for querying by function (common filter)
CREATE INDEX IF NOT EXISTS idx_users_profile_function
ON users ((profile->>'function'));

-- Comment
COMMENT ON COLUMN users.profile IS 'Structured user profile generated from resume + preferences. See UserProfile schema in matching/models.py.';
