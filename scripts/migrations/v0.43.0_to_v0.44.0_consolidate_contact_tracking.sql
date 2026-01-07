-- Migration: v0.43.0 to v0.44.0
-- Description: Consolidate contact tracking into sequence_enrollments
--
-- Changes:
-- 1. Add notes column to sequence_enrollments (for user notes about enrolled contacts)
-- 2. Drop user_contacts table (redundant - sequence_enrollments is now the source of truth)
--
-- Note: Frontend already uses sequence enrollments exclusively for contact tracking.
-- The user_contacts table and contact_lifecycle_manager were orphaned code.

-- Step 1: Add notes column to sequence_enrollments
ALTER TABLE sequence_enrollments ADD COLUMN IF NOT EXISTS notes TEXT;

-- Step 2: Drop user_contacts indexes
DROP INDEX IF EXISTS idx_user_contacts_user_id;
DROP INDEX IF EXISTS idx_user_contacts_last_activity;
DROP INDEX IF EXISTS idx_user_contacts_last_response;
DROP INDEX IF EXISTS idx_user_contacts_created;

-- Step 3: Drop user_contacts table
DROP TABLE IF EXISTS user_contacts;
