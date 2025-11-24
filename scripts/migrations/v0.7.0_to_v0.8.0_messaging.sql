-- Migration: v0.7.0 to v0.8.0
-- Description: Add messaging infrastructure with Gmail OAuth integration
-- Date: 2025-11-24
--
-- This migration adds email messaging support with:
-- 1. Gmail OAuth token storage (encrypted) on users table
-- 2. Email messages table for tracking sent/received emails
-- 3. Email templates table for hard-coded templates
--
-- Changes:
-- 1. Add Gmail OAuth columns to users table
-- 2. Create email_messages table
-- 3. Create email_templates table
-- 4. Insert default email templates
-- 5. Add indexes for efficient queries

-- ============================================
-- ADD GMAIL OAUTH COLUMNS TO USERS
-- ============================================

-- Gmail OAuth tokens (stored encrypted using Fernet)
ALTER TABLE users ADD COLUMN IF NOT EXISTS gmail_access_token_encrypted BYTEA;
ALTER TABLE users ADD COLUMN IF NOT EXISTS gmail_refresh_token_encrypted BYTEA;
ALTER TABLE users ADD COLUMN IF NOT EXISTS gmail_token_expires_at TIMESTAMP;
ALTER TABLE users ADD COLUMN IF NOT EXISTS gmail_email VARCHAR(255);
ALTER TABLE users ADD COLUMN IF NOT EXISTS gmail_connected_at TIMESTAMP;

-- Column comments
COMMENT ON COLUMN users.gmail_access_token_encrypted IS 'Fernet-encrypted Gmail OAuth access token';
COMMENT ON COLUMN users.gmail_refresh_token_encrypted IS 'Fernet-encrypted Gmail OAuth refresh token';
COMMENT ON COLUMN users.gmail_token_expires_at IS 'When the access token expires';
COMMENT ON COLUMN users.gmail_email IS 'Gmail email address associated with OAuth';
COMMENT ON COLUMN users.gmail_connected_at IS 'When user connected their Gmail account';

-- ============================================
-- CREATE EMAIL MESSAGES TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS email_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID REFERENCES contacts(id) ON DELETE SET NULL,
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,

    -- Email content
    from_email VARCHAR(255) NOT NULL,
    to_email VARCHAR(255) NOT NULL,
    subject TEXT NOT NULL,
    body_text TEXT NOT NULL,

    -- Gmail tracking
    gmail_message_id VARCHAR(255),
    gmail_thread_id VARCHAR(255),

    -- Status
    direction VARCHAR(10) NOT NULL,  -- 'sent' or 'received'
    status VARCHAR(20) DEFAULT 'sent',

    -- Template tracking
    template_id VARCHAR(50),

    -- Timestamps
    sent_at TIMESTAMP,
    received_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for email_messages
CREATE INDEX IF NOT EXISTS idx_email_messages_user_id ON email_messages(user_id);
CREATE INDEX IF NOT EXISTS idx_email_messages_contact_id ON email_messages(contact_id);
CREATE INDEX IF NOT EXISTS idx_email_messages_company_id ON email_messages(company_id);
CREATE INDEX IF NOT EXISTS idx_email_messages_gmail_thread ON email_messages(gmail_thread_id);
CREATE INDEX IF NOT EXISTS idx_email_messages_gmail_message ON email_messages(gmail_message_id);
CREATE INDEX IF NOT EXISTS idx_email_messages_direction ON email_messages(user_id, direction);
CREATE INDEX IF NOT EXISTS idx_email_messages_created ON email_messages(created_at DESC);

-- Update trigger for email_messages
CREATE TRIGGER update_email_messages_updated_at
    BEFORE UPDATE ON email_messages
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Column comments
COMMENT ON TABLE email_messages IS 'Tracks all sent and received emails for the messaging feature';
COMMENT ON COLUMN email_messages.direction IS 'Email direction: sent or received';
COMMENT ON COLUMN email_messages.template_id IS 'Template used to generate email (if any)';
COMMENT ON COLUMN email_messages.gmail_thread_id IS 'Gmail thread ID for conversation threading';

-- ============================================
-- CREATE EMAIL TEMPLATES TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS email_templates (
    id VARCHAR(50) PRIMARY KEY,  -- 'cold_outreach', 'follow_up_1', etc.
    name VARCHAR(255) NOT NULL,
    description TEXT,
    subject_template TEXT NOT NULL,
    body_template TEXT NOT NULL,
    category VARCHAR(50),  -- 'outreach', 'followup', 'thank_you'
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for email_templates
CREATE INDEX IF NOT EXISTS idx_email_templates_category ON email_templates(category);
CREATE INDEX IF NOT EXISTS idx_email_templates_active ON email_templates(is_active) WHERE is_active = TRUE;

-- Column comments
COMMENT ON TABLE email_templates IS 'Hard-coded email templates with variable substitution';
COMMENT ON COLUMN email_templates.id IS 'Template identifier (snake_case)';
COMMENT ON COLUMN email_templates.subject_template IS 'Subject line with {{variable}} placeholders';
COMMENT ON COLUMN email_templates.body_template IS 'Body text with {{variable}} placeholders';

-- ============================================
-- INSERT DEFAULT TEMPLATES
-- ============================================

INSERT INTO email_templates (id, name, description, subject_template, body_template, category)
VALUES
    (
        'cold_outreach',
        'Cold Outreach',
        'Initial outreach email to a new contact',
        'Connecting with you from {{company.name}}',
        'Hi {{contact.first_name}},

I came across your profile and was impressed by your work at {{company.name}}.

I''m {{user.name}}, and I''m currently exploring opportunities in the industry. I''d love to connect and learn more about your experience.

Would you be open to a brief conversation?

Best regards,
{{user.name}}',
        'outreach'
    ),
    (
        'follow_up_1',
        'First Follow-up',
        'First follow-up after initial outreach (7 days)',
        'Following up - {{user.name}}',
        'Hi {{contact.first_name}},

I wanted to follow up on my previous email. I understand you''re busy, but I''d really appreciate the chance to connect.

Would you have 15 minutes for a quick call this week?

Thanks,
{{user.name}}',
        'followup'
    ),
    (
        'follow_up_2',
        'Second Follow-up',
        'Second follow-up after first follow-up (14 days)',
        'Quick follow-up',
        'Hi {{contact.first_name}},

Just wanted to reach out one more time. If now isn''t a good time, I completely understand.

Feel free to reach out whenever works for you.

Best,
{{user.name}}',
        'followup'
    ),
    (
        'thank_you',
        'Thank You',
        'Thank you email after a conversation',
        'Thank you for your time',
        'Hi {{contact.first_name}},

Thank you so much for taking the time to speak with me today. I really enjoyed our conversation and learning more about {{company.name}}.

I''m very excited about the opportunity and look forward to staying in touch.

Best regards,
{{user.name}}',
        'thank_you'
    )
ON CONFLICT (id) DO NOTHING;

-- ============================================
-- UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.8.0', 'Add messaging infrastructure with Gmail OAuth integration');

-- ============================================
-- VERIFICATION
-- ============================================

-- Verify Gmail columns added to users
SELECT
    column_name,
    data_type
FROM information_schema.columns
WHERE table_name = 'users'
    AND column_name LIKE 'gmail%'
ORDER BY column_name;

-- Verify email_messages table created
SELECT
    column_name,
    data_type
FROM information_schema.columns
WHERE table_name = 'email_messages'
ORDER BY ordinal_position;

-- Verify email_templates table and data
SELECT id, name, category FROM email_templates ORDER BY id;

SELECT 'Migration v0.7.0 to v0.8.0 completed successfully!' as result;
