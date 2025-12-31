-- Migration: v0.33.0 to v0.34.0
-- Description: Add company research report columns for Claude web search
-- Date: 2024-12-29

-- Add research report columns to companies table
ALTER TABLE companies
ADD COLUMN IF NOT EXISTS research_report JSONB,
ADD COLUMN IF NOT EXISTS research_report_generated_at TIMESTAMPTZ,
ADD COLUMN IF NOT EXISTS research_status VARCHAR(20) DEFAULT NULL;  -- 'generating', 'completed', 'failed'

-- Index for checking stale reports efficiently
CREATE INDEX IF NOT EXISTS idx_companies_research_generated_at
ON companies(research_report_generated_at)
WHERE research_report IS NOT NULL;

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.34.0', 'Add company research report columns for Claude web search');
