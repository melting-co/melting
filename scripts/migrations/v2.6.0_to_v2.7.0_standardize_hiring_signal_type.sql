-- Migration: v2.6.0 to v2.7.0
-- Description: Standardize hiring signal_type from 'new_jobs' to 'hiring'
-- Date: 2026-01-29

-- Update existing signals with signal_type='new_jobs' to 'hiring'
UPDATE signals SET signal_type = 'hiring' WHERE signal_type = 'new_jobs';
