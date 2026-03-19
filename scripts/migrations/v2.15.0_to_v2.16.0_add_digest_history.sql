-- Migration: v2.15.0 → v2.16.0
-- Add digest_history table for daily digest audit trail

CREATE TABLE IF NOT EXISTS digest_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    digest_date DATE NOT NULL,
    digest_json JSONB NOT NULL,
    email_sent BOOLEAN DEFAULT FALSE,
    email_message_id VARCHAR(255),
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(user_id, digest_date)
);

CREATE INDEX idx_digest_history_user ON digest_history(user_id);
CREATE INDEX idx_digest_history_date ON digest_history(digest_date);

-- Record migration
INSERT INTO schema_migrations (version, description)
VALUES ('v2.16.0', 'Add digest_history table for daily digest audit trail')
ON CONFLICT (version) DO NOTHING;
