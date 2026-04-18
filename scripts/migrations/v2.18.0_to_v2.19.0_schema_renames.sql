-- Migration: v2.18.0 to v2.19.0
-- Description: Rename ambiguous tables and columns for clarity
-- Date: 2026-04-18

-- 1. applications → signup_applications
ALTER TABLE applications RENAME TO signup_applications;

-- 2. tasks → user_tasks
ALTER TABLE tasks RENAME TO user_tasks;

-- 3. api_usage → external_api_usage
ALTER TABLE api_usage RENAME TO external_api_usage;

-- 4. companies.signals → companies.signals_snapshot
ALTER TABLE companies RENAME COLUMN signals TO signals_snapshot;
