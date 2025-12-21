-- Migration: v0.26.0 to v0.27.0
-- Description: Backfill missing 'sources' field in daily_intelligence_reports companies JSONB
-- Date: 2024-12-20

-- Backfill sources array for existing report companies that don't have it
UPDATE daily_intelligence_reports
SET companies = (
    SELECT jsonb_agg(
        CASE
            WHEN company ? 'sources' THEN company
            ELSE company || '{"sources": []}'::jsonb
        END
    )
    FROM jsonb_array_elements(companies) AS company
)
WHERE companies IS NOT NULL
  AND jsonb_array_length(companies) > 0;

-- Update schema version
UPDATE schema_version SET version = '0.27.0';
