-- Migration: v0.16.0 to v0.17.0
-- Description: Add unified api_usage table for all external API tracking
-- Date: 2025-12-03

-- ============================================
-- UNIFIED API USAGE TABLE
-- ============================================
-- Consolidates tracking for all external APIs:
-- - Apollo (credits, monthly quota)
-- - Gmail (calls, no quota)
-- - OpenAI (tokens, daily quota)

CREATE TABLE api_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    service_type VARCHAR(50) NOT NULL,  -- 'apollo', 'gmail', 'openai'
    operation_type VARCHAR(100) NOT NULL,  -- 'enrich_organization', 'send_email', 'chat_completion'
    units_used INTEGER DEFAULT 1,  -- credits for Apollo, calls for Gmail, tokens for OpenAI
    resource_type VARCHAR(50),  -- 'company', 'contact', 'email', 'conversation'
    resource_id VARCHAR(255),  -- ID of the resource operated on
    request_metadata JSONB DEFAULT '{}',  -- model, prompt_tokens, completion_tokens, etc.
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- For user+service queries with time filtering (used for monthly/daily aggregations)
CREATE INDEX idx_api_usage_user_service_created ON api_usage(user_id, service_type, created_at);

-- For operation breakdowns
CREATE INDEX idx_api_usage_service_operation ON api_usage(service_type, operation_type);

-- For admin queries (all users by service)
CREATE INDEX idx_api_usage_service_created ON api_usage(service_type, created_at);

-- For user queries (get all usage for a user)
CREATE INDEX idx_api_usage_user_created ON api_usage(user_id, created_at DESC);

-- ============================================
-- DATA MIGRATION FROM apollo_usage
-- ============================================
-- Migrate existing Apollo usage data to the new unified table

INSERT INTO api_usage (
    id,
    user_id,
    service_type,
    operation_type,
    units_used,
    resource_type,
    resource_id,
    request_metadata,
    created_at
)
SELECT
    id,
    user_id,
    'apollo' as service_type,
    operation_type,
    credits_used as units_used,
    resource_type,
    resource_id::VARCHAR(255),
    request_metadata,
    created_at
FROM apollo_usage
WHERE user_id IS NOT NULL;  -- Skip orphaned records

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.17.0', 'Add unified api_usage table for all external API tracking');
