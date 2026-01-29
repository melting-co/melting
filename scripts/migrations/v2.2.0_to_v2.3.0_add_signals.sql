-- Migration: v2.2.0 -> v2.3.0
-- Description: Add signals table for funding/hiring signals from scrapers
-- Date: 2026-01-17

-- ============================================
-- ADD SIGNALS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS signals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,  -- NULL until processed

    -- Company info (for matching)
    company_name VARCHAR(255) NOT NULL,
    company_domain VARCHAR(255),

    -- Signal classification
    category VARCHAR(50) NOT NULL,    -- company_funding, company_hiring
    signal_type VARCHAR(50) NOT NULL, -- funding, hiring, news

    -- Source info
    source VARCHAR(50) NOT NULL,      -- techcrunch, builtin_nyc, yc, venturefizz, startups_gallery
    source_url TEXT NOT NULL,

    -- Content
    title TEXT NOT NULL,
    signal_date DATE,
    data JSONB,                       -- Additional structured data (amount, round, lead_investor, etc.)

    -- Processing state
    processed_at TIMESTAMPTZ,         -- NULL = unprocessed

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Unique constraint: one signal per source + URL
    UNIQUE(source, source_url)
);

-- Signals indexes
CREATE INDEX IF NOT EXISTS idx_signals_company_id ON signals(company_id) WHERE company_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_signals_unprocessed ON signals(created_at) WHERE processed_at IS NULL;
CREATE INDEX IF NOT EXISTS idx_signals_source ON signals(source);
CREATE INDEX IF NOT EXISTS idx_signals_category ON signals(category);
CREATE INDEX IF NOT EXISTS idx_signals_company_domain ON signals(company_domain) WHERE company_domain IS NOT NULL;

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.3.0', 'Add signals table for funding/hiring signals from scrapers')
ON CONFLICT (version) DO NOTHING;
