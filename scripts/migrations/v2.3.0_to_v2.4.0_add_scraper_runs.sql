-- Migration: v2.3.0 -> v2.4.0
-- Description: Add scraper_runs table for tracking signal scraper executions
-- Date: 2026-01-23

-- ============================================
-- ADD SCRAPER_RUNS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS scraper_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source VARCHAR(50) NOT NULL,
    run_type VARCHAR(20) NOT NULL DEFAULT 'manual',
    status VARCHAR(20) NOT NULL DEFAULT 'running',

    -- Upload results
    signals_scraped INT DEFAULT 0,
    signals_uploaded INT DEFAULT 0,
    duplicates_skipped INT DEFAULT 0,

    -- Process results (NULL until processed)
    signals_processed INT,
    signals_linked INT,
    signals_unlinked INT,

    -- Error tracking
    error_message TEXT,

    -- Flexible metadata
    client_metadata JSONB,

    -- Timestamps
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_scraper_runs_source ON scraper_runs(source);
CREATE INDEX IF NOT EXISTS idx_scraper_runs_status ON scraper_runs(status);
CREATE INDEX IF NOT EXISTS idx_scraper_runs_started_at ON scraper_runs(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_scraper_runs_source_started ON scraper_runs(source, started_at DESC);

-- Grant permissions to app user
GRANT ALL ON scraper_runs TO melting;

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.4.0', 'Add scraper_runs table for tracking signal scraper executions')
ON CONFLICT (version) DO NOTHING;
