-- Migration: v2.12.0 to v2.13.0
-- Description: Create interviews table for first-class interview tracking
-- Date: 2026-03-10
--
-- Changes:
-- 1. Create interviews table with scheduling, type, status, outcome
-- 2. Create indexes for common query patterns
-- 3. Attach updated_at trigger
-- 4. Backfill existing interview data from job_tracking.interview_date

-- ============================================
-- 1. CREATE INTERVIEWS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS interviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID REFERENCES jobs(id) ON DELETE SET NULL,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,

    -- Scheduling
    scheduled_at TIMESTAMPTZ NOT NULL,
    duration_minutes INT DEFAULT 60,
    location TEXT,

    -- Type and status
    interview_type VARCHAR(30) NOT NULL,
    round_number INT DEFAULT 1,
    status VARCHAR(20) DEFAULT 'scheduled',

    -- Outcome (after completion)
    outcome VARCHAR(20),
    outcome_notes TEXT,

    -- User notes
    prep_notes TEXT,
    notes TEXT,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================
-- 2. INDEXES
-- ============================================

CREATE INDEX IF NOT EXISTS idx_interviews_user_id ON interviews(user_id);
CREATE INDEX IF NOT EXISTS idx_interviews_job_id ON interviews(job_id);
CREATE INDEX IF NOT EXISTS idx_interviews_company_id ON interviews(company_id);
CREATE INDEX IF NOT EXISTS idx_interviews_scheduled_at ON interviews(scheduled_at);
CREATE INDEX IF NOT EXISTS idx_interviews_status ON interviews(status);

-- ============================================
-- 3. TRIGGER
-- ============================================

CREATE TRIGGER update_interviews_updated_at
    BEFORE UPDATE ON interviews
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- 4. BACKFILL FROM job_tracking.interview_date
-- ============================================

-- Migrate existing interview_date data into the new interviews table.
-- Uses NOT EXISTS for idempotency (safe to run multiple times).
INSERT INTO interviews (user_id, job_id, company_id, scheduled_at, interview_type, status)
SELECT
    jt.user_id,
    jt.job_id,
    j.company_id,
    jt.interview_date,
    'other',
    CASE
        WHEN jt.interview_date < NOW() THEN 'completed'
        ELSE 'scheduled'
    END
FROM job_tracking jt
JOIN jobs j ON j.id = jt.job_id
WHERE jt.interview_date IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM interviews i
      WHERE i.user_id = jt.user_id
        AND i.job_id = jt.job_id
        AND i.scheduled_at = jt.interview_date
  );

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.13.0', 'Create interviews table for first-class interview tracking')
ON CONFLICT DO NOTHING;
