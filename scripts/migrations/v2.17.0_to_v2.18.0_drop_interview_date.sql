-- Migration: v2.17.0 to v2.18.0
-- Description: Drop interview_date from job_tracking — interviews table is the source of truth
-- Date: 2026-04-17

ALTER TABLE job_tracking DROP COLUMN interview_date;
