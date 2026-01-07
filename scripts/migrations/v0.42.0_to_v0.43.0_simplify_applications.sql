-- Migration: v0.42.0 to v0.43.0
-- Description: Simplify applications form - replace text fields with multiple choice
-- Date: 2026-01-07

-- ============================================
-- DROP OLD TEXT COLUMNS
-- ============================================

ALTER TABLE applications DROP COLUMN IF EXISTS why_join;
ALTER TABLE applications DROP COLUMN IF EXISTS current_activities;
ALTER TABLE applications DROP COLUMN IF EXISTS background;
ALTER TABLE applications DROP COLUMN IF EXISTS looking_for;
ALTER TABLE applications DROP COLUMN IF EXISTS job_search_process;
ALTER TABLE applications DROP COLUMN IF EXISTS job_priorities;

-- ============================================
-- ADD NEW MULTIPLE CHOICE COLUMNS
-- ============================================

-- Job search stage (required)
ALTER TABLE applications ADD COLUMN job_search_stage VARCHAR(50) NOT NULL DEFAULT 'just_exploring'
    CHECK (job_search_stage IN ('actively_interviewing', 'casually_looking', 'starting_soon', 'just_exploring'));

-- Urgency (required)
ALTER TABLE applications ADD COLUMN urgency VARCHAR(50) NOT NULL DEFAULT 'just_exploring'
    CHECK (urgency IN ('asap', 'within_3_months', 'just_exploring'));

-- Current status (required)
ALTER TABLE applications ADD COLUMN current_status VARCHAR(50) NOT NULL DEFAULT 'employed'
    CHECK (current_status IN ('employed', 'unemployed', 'freelancing', 'student'));

-- Optional text fields
ALTER TABLE applications ADD COLUMN referral_source TEXT;
ALTER TABLE applications ADD COLUMN additional_info TEXT;

-- Remove defaults after migration (new applications must provide values)
ALTER TABLE applications ALTER COLUMN job_search_stage DROP DEFAULT;
ALTER TABLE applications ALTER COLUMN urgency DROP DEFAULT;
ALTER TABLE applications ALTER COLUMN current_status DROP DEFAULT;

-- ============================================
-- UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.43.0', 'Simplify applications form - replace text fields with multiple choice');
