-- Migration: v2.11.0 to v2.12.0
-- Description: Create tasks table for unified task system
-- Date: 2026-03-06
--
-- Changes:
-- 1. Create tasks table with persistent state, priorities, due dates
-- 2. Create indexes for common query patterns
-- 3. Attach updated_at trigger

-- ============================================
-- 1. CREATE TASKS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Content
    title VARCHAR(255) NOT NULL,
    description TEXT,

    -- Classification
    type VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',

    -- Scheduling
    due_date TIMESTAMPTZ,

    -- Entity links
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,
    job_id UUID REFERENCES jobs(id) ON DELETE CASCADE,
    contact_id UUID REFERENCES contacts(id) ON DELETE CASCADE,

    -- Source reference (for dedup + auto-completion)
    source_id UUID,

    -- Timestamps
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================
-- 2. INDEXES
-- ============================================

CREATE INDEX IF NOT EXISTS idx_tasks_user_status ON tasks(user_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_user_type ON tasks(user_id, type);
CREATE INDEX IF NOT EXISTS idx_tasks_user_company ON tasks(user_id, company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_tasks_user_due_date ON tasks(user_id, due_date) WHERE due_date IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_tasks_source ON tasks(user_id, type, source_id) WHERE source_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_tasks_user_job ON tasks(user_id, type, job_id) WHERE job_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_tasks_user_contact ON tasks(user_id, type, contact_id) WHERE contact_id IS NOT NULL;

-- ============================================
-- 3. TRIGGER
-- ============================================

CREATE TRIGGER update_tasks_updated_at
    BEFORE UPDATE ON tasks
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- 4. BACKFILL FROM EXISTING STATE
-- ============================================

-- 4a. APPLICATION (REVIEW) — draft applications
INSERT INTO tasks (user_id, title, type, status, priority, company_id, job_id)
SELECT jt.user_id,
       'Review application for ' || j.title,
       'application', 'pending', 'medium',
       j.company_id, jt.job_id
FROM job_tracking jt
JOIN jobs j ON j.id = jt.job_id
WHERE jt.application_state = 'draft';

-- 4b. APPLICATION (APPLY) — saved jobs without application
INSERT INTO tasks (user_id, title, type, status, priority, company_id, job_id)
SELECT jt.user_id,
       'Apply to ' || j.title || ' at ' || COALESCE(c.name, 'Unknown'),
       'application', 'pending', 'medium',
       j.company_id, jt.job_id
FROM job_tracking jt
JOIN jobs j ON j.id = jt.job_id
LEFT JOIN companies c ON c.id = j.company_id
WHERE jt.status = 'saved' AND jt.application_state IS NULL;

-- 4c. INTERVIEW — scheduled interviews
INSERT INTO tasks (user_id, title, type, status, priority, due_date, company_id, job_id)
SELECT jt.user_id,
       'Prepare for interview at ' || COALESCE(c.name, 'Unknown'),
       'interview', 'pending', 'high',
       jt.interview_date,
       j.company_id, jt.job_id
FROM job_tracking jt
JOIN jobs j ON j.id = jt.job_id
LEFT JOIN companies c ON c.id = j.company_id
WHERE jt.interview_date IS NOT NULL AND jt.status = 'interviewing';

-- 4d. EMAIL — pending sequence drafts
INSERT INTO tasks (user_id, title, type, status, priority, company_id, contact_id, source_id)
SELECT ct.user_id,
       'Send email to ' || COALESCE(co.first_name || ' ' || co.last_name, 'Unknown'),
       'email', 'pending', 'medium',
       co.company_id, ct.contact_id, ct.draft_message_id
FROM contact_tracking ct
JOIN contacts co ON co.id = ct.contact_id
WHERE ct.enrollment_status = 'draft_pending' AND ct.draft_message_id IS NOT NULL;

-- 4e. RESPOND — contacts who replied
INSERT INTO tasks (user_id, title, type, status, priority, company_id, contact_id)
SELECT ct.user_id,
       'Reply to ' || COALESCE(co.first_name || ' ' || co.last_name, 'Unknown'),
       'respond', 'pending', 'high',
       co.company_id, ct.contact_id
FROM contact_tracking ct
JOIN contacts co ON co.id = ct.contact_id
WHERE ct.last_response_at IS NOT NULL
  AND ct.last_response_at > COALESCE(ct.last_contacted_at, '1970-01-01');

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.12.0', 'Create tasks table for unified task system')
ON CONFLICT DO NOTHING;
