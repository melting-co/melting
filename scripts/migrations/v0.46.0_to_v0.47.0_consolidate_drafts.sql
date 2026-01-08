-- Migration: v0.46.0 to v0.47.0
-- Consolidate drafts: move draft storage from sequence_enrollments to email_messages
--
-- Changes:
-- 1. Add draft_message_id column to sequence_enrollments
-- 2. Migrate existing draft_subject/draft_body to email_messages table
-- 3. Drop draft_subject, draft_body, draft_generated_at columns
-- 4. Update indexes

-- Step 1: Add the new column
ALTER TABLE sequence_enrollments
ADD COLUMN draft_message_id UUID REFERENCES email_messages(id) ON DELETE SET NULL;

-- Step 2: Migrate existing drafts to email_messages
-- For each enrollment with a draft, create a message record and link it
-- This requires joining with company_sequences to get user_id and company_id
INSERT INTO email_messages (
    user_id,
    contact_id,
    company_id,
    from_email,
    to_email,
    to_name,
    subject,
    body_text,
    direction,
    status,
    message_type,
    created_at,
    updated_at
)
SELECT
    cs.user_id,
    se.contact_id,
    cs.company_id,
    COALESCE(u.gmail_email, u.email) as from_email,
    c.email as to_email,
    CONCAT(c.first_name, ' ', c.last_name) as to_name,
    se.draft_subject,
    se.draft_body,
    'sent' as direction,
    'draft' as status,
    'cold_outreach' as message_type,
    COALESCE(se.draft_generated_at, NOW()) as created_at,
    COALESCE(se.draft_generated_at, NOW()) as updated_at
FROM sequence_enrollments se
JOIN company_sequences cs ON se.sequence_id = cs.id
JOIN users u ON cs.user_id = u.id
JOIN contacts c ON se.contact_id = c.id
WHERE se.draft_subject IS NOT NULL
  AND se.draft_body IS NOT NULL
  AND c.email IS NOT NULL;

-- Step 3: Link the created messages back to enrollments
-- Use a CTE to match by user_id, contact_id, company_id, and draft status
WITH draft_matches AS (
    SELECT DISTINCT ON (se.id)
        se.id as enrollment_id,
        em.id as message_id
    FROM sequence_enrollments se
    JOIN company_sequences cs ON se.sequence_id = cs.id
    JOIN email_messages em ON (
        em.user_id = cs.user_id
        AND em.contact_id = se.contact_id
        AND em.company_id = cs.company_id
        AND em.status = 'draft'
        AND em.subject = se.draft_subject
    )
    WHERE se.draft_subject IS NOT NULL
    ORDER BY se.id, em.created_at DESC
)
UPDATE sequence_enrollments se
SET draft_message_id = dm.message_id
FROM draft_matches dm
WHERE se.id = dm.enrollment_id;

-- Step 4: Drop the old columns
ALTER TABLE sequence_enrollments
DROP COLUMN draft_subject,
DROP COLUMN draft_body,
DROP COLUMN draft_generated_at;

-- Step 5: Update indexes
-- Drop old index that used status = 'draft_pending'
DROP INDEX IF EXISTS idx_sequence_enrollments_drafts;
DROP INDEX IF EXISTS idx_sequence_enrollments_next_step;

-- Create new indexes
CREATE INDEX idx_sequence_enrollments_next_step ON sequence_enrollments(next_step_at)
    WHERE status = 'active' AND next_step_at IS NOT NULL AND draft_message_id IS NULL;
CREATE INDEX idx_sequence_enrollments_drafts ON sequence_enrollments(sequence_id)
    WHERE draft_message_id IS NOT NULL;
CREATE INDEX idx_sequence_enrollments_draft_message ON sequence_enrollments(draft_message_id)
    WHERE draft_message_id IS NOT NULL;
