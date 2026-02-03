-- Migration: v2.7.0 to v2.8.0
-- Description: Add application automation fields to job_tracking table
-- Date: 2026-02-01

-- ============================================
-- ADD APPLICATION AUTOMATION COLUMNS
-- ============================================

-- form_url: Actual apply form URL (may differ from job listing URL)
-- The job.application_url is the job LISTING page
-- form_url is the actual APPLICATION FORM discovered by the extension
ALTER TABLE job_tracking ADD COLUMN IF NOT EXISTS form_url TEXT;

-- application_state: Current state of the application process
-- null = not started, 'draft' = form filled/saved, 'submitted' = successfully submitted, 'failed' = submission failed
ALTER TABLE job_tracking ADD COLUMN IF NOT EXISTS application_state VARCHAR(50);

-- application_submitted_at: Timestamp when application was successfully submitted
ALTER TABLE job_tracking ADD COLUMN IF NOT EXISTS application_submitted_at TIMESTAMPTZ;

-- application_draft: Saved fill values and form structure (JSONB)
-- Structure: { fill_values: {field_id: value}, form_structure: {...}, created_at, updated_at }
ALTER TABLE job_tracking ADD COLUMN IF NOT EXISTS application_draft JSONB;

-- application_error: Error message if application submission failed
ALTER TABLE job_tracking ADD COLUMN IF NOT EXISTS application_error TEXT;

-- ============================================
-- INDEXES
-- ============================================

-- Index for querying by application state (for get_pending_applications tool)
CREATE INDEX IF NOT EXISTS idx_job_tracking_application_state
ON job_tracking(user_id, application_state)
WHERE application_state IS NOT NULL;

-- Index for looking up drafts by form_url (for auto-restore)
CREATE INDEX IF NOT EXISTS idx_job_tracking_form_url
ON job_tracking(user_id, form_url)
WHERE form_url IS NOT NULL;

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.8.0', 'Add application automation fields to job_tracking')
ON CONFLICT (version) DO NOTHING;
