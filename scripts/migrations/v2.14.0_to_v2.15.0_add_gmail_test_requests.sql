-- Migration: v2.14.0 → v2.15.0
-- Add gmail_test_requests table for managing Gmail OAuth test user access.
-- Users request access, admins resolve requests after adding them in GCP.

BEGIN;

CREATE TABLE gmail_test_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'resolved')),
    requested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,
    resolved_by UUID REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_gmail_test_requests_status ON gmail_test_requests(status);
CREATE INDEX idx_gmail_test_requests_user_id ON gmail_test_requests(user_id);

CREATE TRIGGER update_gmail_test_requests_updated_at
    BEFORE UPDATE ON gmail_test_requests
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

COMMIT;
