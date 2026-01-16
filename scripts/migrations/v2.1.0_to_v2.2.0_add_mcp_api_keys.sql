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
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.2.0', 'Add mcp_api_keys table for MCP server authentication')
ON CONFLICT DO NOTHING;
