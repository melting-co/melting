-- Migration: v2.1.0 to v2.2.0
-- Description: Add mcp_api_keys table for MCP server authentication
-- Date: 2025-01-16

-- ============================================
-- MCP API KEYS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS mcp_api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Key identification (hash only - plaintext shown once at creation)
    key_prefix VARCHAR(8) NOT NULL,  -- First 8 chars for identification (mk_abc123)
    key_hash VARCHAR(64) NOT NULL,   -- SHA-256 hash of full key

    -- Metadata
    name VARCHAR(255) NOT NULL,      -- User-provided label (e.g., "Claude Desktop")

    -- Usage tracking
    last_used_at TIMESTAMPTZ,
    times_used INTEGER DEFAULT 0,

    -- Revocation
    revoked_at TIMESTAMPTZ,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- MCP API keys indexes
CREATE INDEX IF NOT EXISTS idx_mcp_api_keys_user ON mcp_api_keys(user_id);
CREATE INDEX IF NOT EXISTS idx_mcp_api_keys_prefix ON mcp_api_keys(key_prefix);
CREATE INDEX IF NOT EXISTS idx_mcp_api_keys_hash ON mcp_api_keys(key_hash);
CREATE INDEX IF NOT EXISTS idx_mcp_api_keys_active ON mcp_api_keys(user_id) WHERE revoked_at IS NULL;

-- ============================================
-- MCP OAUTH TABLES (OAuth 2.1 support)
-- ============================================

-- OAuth clients (public + registered via Dynamic Client Registration)
CREATE TABLE IF NOT EXISTS mcp_oauth_clients (
    client_id VARCHAR(255) PRIMARY KEY,  -- URL for CIMD clients, generated ID for registered
    client_name VARCHAR(255) NOT NULL,
    redirect_uris JSONB NOT NULL,        -- Array of allowed redirect URIs
    grant_types JSONB DEFAULT '["authorization_code", "refresh_token"]',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Authorization codes (single-use, PKCE required)
CREATE TABLE IF NOT EXISTS mcp_oauth_authorization_codes (
    code_hash VARCHAR(64) PRIMARY KEY,   -- SHA-256 hash of the code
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

-- User consent records (skip consent for repeat authorizations)
-- Scopes stored as sorted JSONB array to ensure consistent uniqueness checks
CREATE TABLE IF NOT EXISTS mcp_oauth_consents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_id VARCHAR(255) NOT NULL REFERENCES mcp_oauth_clients(client_id) ON DELETE CASCADE,
    scopes JSONB NOT NULL,               -- Sorted array: ["mcp:read", "mcp:write"]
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
    -- Grace period support for refresh token rotation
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
-- Usage: SELECT normalize_scopes('mcp:write mcp:read') → '["mcp:read", "mcp:write"]'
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

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.2.0', 'Add MCP API keys and OAuth 2.1 tables')
ON CONFLICT DO NOTHING;
