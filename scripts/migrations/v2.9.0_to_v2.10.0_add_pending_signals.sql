-- Migration: v2.9.0 to v2.10.0
-- Description: Add pending_signals table for raw-first signal extraction pipeline
-- Date: 2026-03-02
--
-- Raw extracted signals are saved to pending_signals before company resolution.
-- This separates fast extraction from slow resolution for fault tolerance.
-- Resolved signals are promoted to the signals table.

CREATE TABLE IF NOT EXISTS pending_signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Signal data (mirrors signals table fields)
    company_name VARCHAR(255) NOT NULL,
    company_domain VARCHAR(255),
    category VARCHAR(50) NOT NULL,        -- "company_funding" | "company_hiring"
    signal_type VARCHAR(50) NOT NULL,     -- "funding" | "hiring" | "news"
    source VARCHAR(50) NOT NULL,
    source_url TEXT NOT NULL,
    title TEXT NOT NULL,
    signal_date DATE,
    data JSONB,

    -- Resolution tracking
    company_id UUID REFERENCES companies(id),  -- NULL until resolved
    resolved_at TIMESTAMPTZ,
    resolution_method VARCHAR(20),              -- 'search', 'apollo', 'manual'

    -- Metadata
    extracted_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Deduplication
    UNIQUE(source, source_url)
);

-- Index for finding unresolved signals efficiently
CREATE INDEX IF NOT EXISTS idx_pending_signals_unresolved
    ON pending_signals(created_at)
    WHERE company_id IS NULL;

-- Index for filtering by source
CREATE INDEX IF NOT EXISTS idx_pending_signals_source
    ON pending_signals(source);

-- Register migration
INSERT INTO schema_migrations (version, description)
VALUES ('2.10.0', 'Add pending_signals table for raw-first signal extraction pipeline')
ON CONFLICT DO NOTHING;
