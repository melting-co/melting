-- Migration: v2.16.0 → v2.17.0
-- Add culture review columns to companies table

ALTER TABLE companies ADD COLUMN IF NOT EXISTS culture_review_status VARCHAR(20);
ALTER TABLE companies ADD COLUMN IF NOT EXISTS culture_review JSONB;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS culture_review_generated_at TIMESTAMPTZ;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS culture_review_error TEXT;

CREATE INDEX IF NOT EXISTS idx_companies_culture_review_status ON companies(culture_review_status);

-- Record migration
INSERT INTO schema_migrations (version, description)
VALUES ('v2.17.0', 'Add culture review columns to companies table')
ON CONFLICT (version) DO NOTHING;
