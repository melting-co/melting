-- Migration: v0.40.0 to v0.41.0
-- Description: Refactor users table structure
--   - Add top-level columns for frequently accessed user info (first_name, last_name, etc.)
--   - Rename 'details' to 'preferences' and restructure
--   - Rename 'profile' to 'ai_profile' for clarity
--   - Drop unused 'skills' column

-- ============================================
-- STEP 1: Add new top-level columns
-- ============================================

ALTER TABLE users ADD COLUMN IF NOT EXISTS first_name VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS last_name VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS linkedin_url TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS github_username VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_number VARCHAR(50);

-- ============================================
-- STEP 2: Migrate data from details.profile to new columns
-- ============================================

-- Extract full_name and split into first_name/last_name
UPDATE users
SET
    first_name = CASE
        WHEN details->'profile'->>'full_name' IS NOT NULL
        THEN split_part(details->'profile'->>'full_name', ' ', 1)
        WHEN details->'profile'->>'display_name' IS NOT NULL
        THEN split_part(details->'profile'->>'display_name', ' ', 1)
        ELSE NULL
    END,
    last_name = CASE
        WHEN details->'profile'->>'full_name' IS NOT NULL
        THEN NULLIF(
            trim(substring(details->'profile'->>'full_name' from position(' ' in details->'profile'->>'full_name') + 1)),
            ''
        )
        WHEN details->'profile'->>'display_name' IS NOT NULL
        THEN NULLIF(
            trim(substring(details->'profile'->>'display_name' from position(' ' in details->'profile'->>'display_name') + 1)),
            ''
        )
        ELSE NULL
    END,
    linkedin_url = details->'profile'->>'linkedin_url',
    github_username = details->'profile'->>'github_username',
    phone_number = details->'profile'->>'phone_number'
WHERE details->'profile' IS NOT NULL;

-- ============================================
-- STEP 3: Rename 'profile' column to 'ai_profile'
-- ============================================

ALTER TABLE users RENAME COLUMN profile TO ai_profile;

-- ============================================
-- STEP 4: Restructure 'details' to 'preferences'
-- Build new preferences JSONB from existing job_preferences and email_preferences
-- ============================================

-- Add new preferences column
ALTER TABLE users ADD COLUMN IF NOT EXISTS preferences JSONB DEFAULT '{}'::JSONB;

-- Migrate data: details.job_preferences -> preferences.job
--               details.email_preferences -> preferences.email
UPDATE users
SET preferences = jsonb_build_object(
    'job', COALESCE(details->'job_preferences', '{}'::jsonb),
    'email', COALESCE(details->'email_preferences', '{}'::jsonb)
)
WHERE details IS NOT NULL AND details != '{}'::jsonb;

-- ============================================
-- STEP 5: Drop old columns
-- ============================================

-- Drop the old 'details' column (data migrated to preferences + top-level columns)
ALTER TABLE users DROP COLUMN IF EXISTS details;

-- Drop unused 'skills' column (was never used - skills are in ai_profile)
ALTER TABLE users DROP COLUMN IF EXISTS skills;

-- ============================================
-- STEP 6: Add indexes for new columns
-- ============================================

CREATE INDEX IF NOT EXISTS idx_users_first_name ON users(first_name);
CREATE INDEX IF NOT EXISTS idx_users_last_name ON users(last_name);

-- ============================================
-- Record migration
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.41.0', 'Refactor users table: add name columns, rename profile to ai_profile, rename details to preferences');
