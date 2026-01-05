-- =============================================================================
-- Migration: Add Company Pursuit Feature Tables
-- Version: v0.39.0 to v0.40.0
-- Date: 2026-01-05
-- =============================================================================

BEGIN;

-- =============================================================================
-- 1. company_sequences - One sequence per user+company
-- =============================================================================
CREATE TABLE company_sequences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Sequence definition
    name VARCHAR(255) DEFAULT 'Outreach Sequence',
    template_type VARCHAR(50) DEFAULT 'standard_outreach',
    -- 'standard_outreach', 'warm_introduction', 'post_application', 'reconnection', 'custom'

    status VARCHAR(20) DEFAULT 'draft',
    -- 'draft', 'active', 'paused', 'completed'

    personalization_level VARCHAR(20) DEFAULT 'light',
    -- 'full', 'light', 'templates_only'

    -- Steps stored as JSONB array
    -- [{"step_number": 1, "delay_days": 0, "email_type": "initial", "use_personalization": true}, ...]
    steps JSONB NOT NULL DEFAULT '[]',

    -- Denormalized stats for quick access
    enrolled_count INT DEFAULT 0,
    completed_count INT DEFAULT 0,
    responded_count INT DEFAULT 0,
    pending_draft_count INT DEFAULT 0,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- One sequence per user per company
    UNIQUE(user_id, company_id)
);

CREATE INDEX idx_company_sequences_user ON company_sequences(user_id);
CREATE INDEX idx_company_sequences_company ON company_sequences(company_id);
CREATE INDEX idx_company_sequences_status ON company_sequences(status) WHERE status = 'active';


-- =============================================================================
-- 2. sequence_enrollments - Contacts enrolled in a sequence
-- =============================================================================
CREATE TABLE sequence_enrollments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sequence_id UUID NOT NULL REFERENCES company_sequences(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- Progress tracking
    current_step INT DEFAULT 1,
    status VARCHAR(20) DEFAULT 'active',
    -- 'active', 'draft_pending', 'paused', 'completed', 'responded', 'bounced', 'error'

    -- Draft content (populated by scheduler, cleared after send)
    draft_subject TEXT,
    draft_body TEXT,
    draft_generated_at TIMESTAMPTZ,

    -- Original subject (for Re: threading in follow-ups)
    original_subject TEXT,

    -- Context tracking (what was used to generate)
    context_used JSONB,
    hooks_used JSONB,

    -- Timing
    enrolled_at TIMESTAMPTZ DEFAULT NOW(),
    next_step_at TIMESTAMPTZ,
    last_sent_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,

    -- Error tracking
    error_message TEXT,
    error_count INT DEFAULT 0,

    -- Prevent duplicate enrollments
    UNIQUE(sequence_id, contact_id)
);

CREATE INDEX idx_sequence_enrollments_sequence ON sequence_enrollments(sequence_id);
CREATE INDEX idx_sequence_enrollments_contact ON sequence_enrollments(contact_id);
CREATE INDEX idx_sequence_enrollments_status ON sequence_enrollments(status);
CREATE INDEX idx_sequence_enrollments_next_step ON sequence_enrollments(next_step_at)
    WHERE status = 'active' AND next_step_at IS NOT NULL;
CREATE INDEX idx_sequence_enrollments_drafts ON sequence_enrollments(sequence_id)
    WHERE status = 'draft_pending';


-- =============================================================================
-- 3. job_activities - Activity timeline for jobs
-- =============================================================================
CREATE TABLE job_activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- Activity type
    activity_type VARCHAR(50) NOT NULL,
    -- 'status_change', 'applied', 'interview_scheduled', 'interview_completed',
    -- 'offer_received', 'rejected', 'note_added', 'follow_up_sent', 'added_from_hunt'

    -- Flexible details
    details JSONB,
    -- For status_change: {"from": "interested", "to": "applied"}
    -- For interview_scheduled: {"datetime": "...", "type": "phone", "with": "..."}
    -- For note_added: {"note": "..."}

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_job_activities_user_job ON job_activities(user_id, job_id);
CREATE INDEX idx_job_activities_job ON job_activities(job_id);
CREATE INDEX idx_job_activities_created ON job_activities(created_at DESC);


-- =============================================================================
-- 4. Modifications to existing tables
-- =============================================================================

-- user_jobs: Add pipeline tracking fields
ALTER TABLE user_jobs
    ADD COLUMN IF NOT EXISTS interview_date TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS offer_details JSONB,
    ADD COLUMN IF NOT EXISTS rejection_reason TEXT,
    ADD COLUMN IF NOT EXISTS priority VARCHAR(20) DEFAULT 'medium';

-- user_companies: Add pursuit tracking
ALTER TABLE user_companies
    ADD COLUMN IF NOT EXISTS pursuit_active BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS pursuit_started_at TIMESTAMPTZ;

-- users: Add notification preferences
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS notification_prefs JSONB DEFAULT '{"draft_digest": true}';


-- =============================================================================
-- 5. Updated triggers for updated_at
-- =============================================================================
CREATE TRIGGER update_company_sequences_updated_at
    BEFORE UPDATE ON company_sequences
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();


-- =============================================================================
-- 6. Register schema version
-- =============================================================================
INSERT INTO schema_version (version, description)
VALUES ('v0.40.0', 'Add company pursuit feature tables (sequences, enrollments, job activities)');

COMMIT;
