-- Migration: v0.20.0 to v0.21.0
-- Description: Drop enrichment_queue table (no longer used after intelligence pipeline refactor)
-- Date: 2025-12-13

-- Drop indexes first
DROP INDEX IF EXISTS idx_enrichment_queue_status;
DROP INDEX IF EXISTS idx_enrichment_queue_domain;
DROP INDEX IF EXISTS idx_enrichment_queue_created_at;
DROP INDEX IF EXISTS idx_enrichment_queue_status_created;
DROP INDEX IF EXISTS idx_enrichment_queue_domain_date;

-- Drop the table
DROP TABLE IF EXISTS enrichment_queue;

-- Update schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.21.0', 'Drop enrichment_queue table (intelligence pipeline refactor)');
