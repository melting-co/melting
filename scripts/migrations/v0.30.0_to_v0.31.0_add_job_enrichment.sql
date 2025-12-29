-- Migration: v0.30.0 to v0.31.0
-- Description: Add job enrichment columns for individual job listing scraping
-- Date: 2024-12-26

-- ============================================
-- ADD JOB ENRICHMENT COLUMNS TO JOBS TABLE
-- ============================================

-- job_details: Structured extraction results from LLM (JSONB for flexibility)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS job_details JSONB;

-- job_details_scraped_at: When the job details were scraped/enriched
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS job_details_scraped_at TIMESTAMP;

-- enrichment_status: Track enrichment state (null = not started, in_progress, completed, failed)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS enrichment_status VARCHAR(20);

-- enrichment_started_at: When enrichment was queued (for timeout detection)
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS enrichment_started_at TIMESTAMP;

-- enrichment_error: Error message if enrichment failed
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS enrichment_error TEXT;

-- ============================================
-- ADD JOBS_ENRICHED COUNTER TO USERS TABLE
-- ============================================

ALTER TABLE users ADD COLUMN IF NOT EXISTS jobs_enriched INTEGER DEFAULT 0;

-- ============================================
-- ADD INDEXES FOR ENRICHMENT LOOKUPS
-- ============================================

-- Index for finding jobs by enrichment status
CREATE INDEX IF NOT EXISTS idx_jobs_enrichment_status ON jobs(enrichment_status)
    WHERE enrichment_status IS NOT NULL;

-- Index for finding stale in_progress enrichments (timeout detection)
CREATE INDEX IF NOT EXISTS idx_jobs_enrichment_started ON jobs(enrichment_started_at)
    WHERE enrichment_status = 'in_progress';

-- ============================================
-- UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.31.0', 'Add job enrichment columns for individual job listing scraping');
