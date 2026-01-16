-- Run this in psql to add OAuth tables to an existing database
-- that already has the v2.2.0 migration (mcp_api_keys) applied

-- OAuth clients (public + registered via Dynamic Client Registration)
CREATE TABLE IF NOT EXISTS mcp_oauth_clients (
    client_id VARCHAR(255) PRIMARY KEY,
    client_name VARCHAR(255) NOT NULL,
    redirect_uris JSONB NOT NULL,
    grant_types JSONB DEFAULT '["authorization_code", "refresh_token"]',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Authorization codes (single-use, PKCE required)
CREATE TABLE IF NOT EXISTS mcp_oauth_authorization_codes (
    code_hash VARCHAR(64) PRIMARY KEY,
    client_id VARCHAR(255) NOT NULL REFERENCES mcp_oauth_clients(client_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    redirect_uri TEXT NOT NULL,
    code_challenge VARCHAR(128) NOT NULL,
    code_challenge_method VARCHAR(10) NOT NULL DEFAULT 'S256',
    scope TEXT,
    resource TEXT,
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_mcp_oauth_codes_expires ON mcp_oauth_authorization_codes(expires_at);

-- User consent records
CREATE TABLE IF NOT EXISTS mcp_oauth_consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_id VARCHAR(255) NOT NULL REFERENCES mcp_oauth_clients(client_id) ON DELETE CASCADE,
    scopes JSONB NOT NULL,
    granted_at TIMESTAMPTZ DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    UNIQUE(user_id, client_id, scopes)
);

CREATE INDEX IF NOT EXISTS idx_mcp_oauth_consents_user ON mcp_oauth_consents(user_id) WHERE revoked_at IS NULL;

-- Tokens (for revocation tracking and refresh token rotation)
CREATE TABLE IF NOT EXISTS mcp_oauth_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id VARCHAR(255) NOT NULL REFERENCES mcp_oauth_clients(client_id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    access_token_jti VARCHAR(64) UNIQUE NOT NULL,
    refresh_token_hash VARCHAR(64) UNIQUE,
    previous_refresh_token_hash VARCHAR(64),
    previous_token_expires_at TIMESTAMPTZ,
    scope TEXT,
    resource TEXT,
    access_token_expires_at TIMESTAMPTZ NOT NULL,
    refresh_token_expires_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_mcp_oauth_tokens_user ON mcp_oauth_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_mcp_oauth_tokens_refresh ON mcp_oauth_tokens(refresh_token_hash) WHERE revoked_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_mcp_oauth_tokens_jti ON mcp_oauth_tokens(access_token_jti);

-- Helper function to normalize scope strings to sorted arrays
CREATE OR REPLACE FUNCTION normalize_scopes(scope_string TEXT)
RETURNS JSONB AS $$
BEGIN
    RETURN (
        SELECT COALESCE(jsonb_agg(scope ORDER BY scope), '[]'::jsonb)
        FROM unnest(string_to_array(scope_string, ' ')) AS scope
        WHERE scope != ''
    );
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Verify tables created
SELECT tablename FROM pg_tables
WHERE schemaname = 'public'
AND tablename LIKE 'mcp_oauth%'
ORDER BY tablename;
