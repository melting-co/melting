-- Migration: v0.17.0 to v0.18.0
-- Description: Add user templates support with user_id, updated_at columns and preferences table
-- Date: 2025-12-04

-- ============================================
-- STEP 1: Add columns to email_templates
-- ============================================

-- Add user_id column for user-owned templates (NULL = system template)
ALTER TABLE email_templates
    ADD COLUMN user_id UUID REFERENCES users(id) ON DELETE CASCADE;

-- Add updated_at column
ALTER TABLE email_templates
    ADD COLUMN updated_at TIMESTAMP DEFAULT NOW();

-- Set updated_at for existing rows
UPDATE email_templates SET updated_at = created_at WHERE updated_at IS NULL;

-- ============================================
-- STEP 2: Add indexes for email_templates
-- ============================================

-- Index for efficient user template queries
CREATE INDEX idx_email_templates_user_id ON email_templates(user_id);

-- Unique constraint: user can't have duplicate template names
-- (system templates have user_id = NULL, so this only applies to user templates)
CREATE UNIQUE INDEX idx_email_templates_user_name
    ON email_templates(user_id, name)
    WHERE user_id IS NOT NULL;

-- ============================================
-- STEP 3: Create user_template_preferences table
-- ============================================

-- Junction table for user preferences on templates (favorites + hidden)
CREATE TABLE user_template_preferences (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    template_id VARCHAR(50) NOT NULL REFERENCES email_templates(id) ON DELETE CASCADE,
    is_favorite BOOLEAN DEFAULT FALSE,
    is_hidden BOOLEAN DEFAULT FALSE,  -- for hiding system templates from user's view
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (user_id, template_id)
);

-- Index for efficient user preferences lookup
CREATE INDEX idx_user_template_preferences_user_id ON user_template_preferences(user_id);

-- ============================================
-- STEP 4: Update schema version
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.18.0', 'Add user templates support with user_id, updated_at columns and preferences table');
