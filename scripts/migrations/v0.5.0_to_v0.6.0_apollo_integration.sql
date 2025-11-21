-- Migration: v0.5.0 to v0.6.0
-- Description: Add Apollo.io API integration support
-- Date: 2025-01-20
--
-- Changes:
-- 1. Add Apollo enrichment fields to companies table
-- 2. Create apollo_usage table for credit tracking
-- 3. Add indexes for efficient querying
--
-- Run this migration to upgrade from v0.5.0 to v0.6.0

-- ============================================
-- COMPANIES TABLE - ADD APOLLO FIELDS
-- ============================================

-- Add Apollo organization ID for linking
ALTER TABLE companies ADD COLUMN IF NOT EXISTS apollo_organization_id VARCHAR(255);

-- Add financial data
ALTER TABLE companies ADD COLUMN IF NOT EXISTS revenue BIGINT;  -- Annual revenue in USD
ALTER TABLE companies ADD COLUMN IF NOT EXISTS funding_stage VARCHAR(100);  -- Series A, B, C, etc.
ALTER TABLE companies ADD COLUMN IF NOT EXISTS funding_total BIGINT;  -- Total funding raised in USD

-- Add contact info
ALTER TABLE companies ADD COLUMN IF NOT EXISTS phone VARCHAR(50);

-- Add tech stack
ALTER TABLE companies ADD COLUMN IF NOT EXISTS technologies JSONB DEFAULT '[]'::JSONB;

-- Track when company was enriched
ALTER TABLE companies ADD COLUMN IF NOT EXISTS enriched_at TIMESTAMP;

-- Index for Apollo organization ID lookups
CREATE INDEX IF NOT EXISTS idx_companies_apollo_org_id ON companies(apollo_organization_id);

-- Index for enrichment timestamp (useful for re-enrichment logic)
CREATE INDEX IF NOT EXISTS idx_companies_enriched_at ON companies(enriched_at);

-- ============================================
-- APOLLO USAGE TRACKING TABLE
-- ============================================

-- Track Apollo API credit consumption for monitoring and quota enforcement
CREATE TABLE apollo_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- What operation consumed credits
    operation_type VARCHAR(50) NOT NULL,  -- 'enrich_organization', 'enrich_person', 'get_job_postings', etc.
    credits_used INTEGER NOT NULL,  -- Number of credits consumed (usually 1, up to 10 for bulk)

    -- Who performed the operation (for per-user quota tracking)
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,  -- Nullable - keep history even if user deleted

    -- What resource was affected (for observability)
    resource_type VARCHAR(50),  -- 'company', 'contact', 'job'
    resource_id UUID,  -- ID of the company/contact/job

    -- Additional context for debugging and analysis
    request_metadata JSONB DEFAULT '{}'::JSONB,  -- Domain, person name, filters used, etc.

    -- Timestamp for monthly quota calculations
    created_at TIMESTAMP DEFAULT NOW()
);

-- Index for monthly usage queries (critical for quota enforcement)
CREATE INDEX idx_apollo_usage_created_at ON apollo_usage(created_at);

-- Index for per-user queries (critical for per-user quota enforcement)
CREATE INDEX idx_apollo_usage_user_id ON apollo_usage(user_id);

-- Index for operation type analysis
CREATE INDEX idx_apollo_usage_operation ON apollo_usage(operation_type);

-- Composite index for monthly user usage (optimization for quota checks)
CREATE INDEX idx_apollo_usage_user_month ON apollo_usage(user_id, created_at);

-- Index for resource tracking
CREATE INDEX idx_apollo_usage_resource ON apollo_usage(resource_type, resource_id);

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

-- Record this migration
INSERT INTO schema_version (version, description)
VALUES ('v0.6.0', 'Add Apollo.io API integration support with credit tracking');
