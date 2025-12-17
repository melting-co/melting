-- Migration: v0.25.0 to v0.26.0
-- Description: Add password reset columns to users table
-- Date: 2025-12-17

-- Add password reset columns to users table
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_reset_token_hash VARCHAR(64);
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_reset_token_expires_at TIMESTAMP;

-- Create index for token lookup
CREATE INDEX IF NOT EXISTS idx_users_password_reset_token ON users(password_reset_token_hash)
    WHERE password_reset_token_hash IS NOT NULL;

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.26.0', 'Add password reset token columns to users table');
