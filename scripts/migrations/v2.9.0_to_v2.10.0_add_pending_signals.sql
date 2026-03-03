-- Migration: v2.9.0 to v2.10.0
-- Description: Add pending_signals table for raw-first signal extraction pipeline
-- Date: 2026-03-02
--
-- Changes:
-- 1. Create pending_signals table with error tracking columns
-- 2. Fix signals dedup: per-event instead of per-article
-- 3. Add unique index on companies(LOWER(domain)) for atomic upsert

-- ============================================
-- 1. PENDING SIGNALS TABLE
-- ============================================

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
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,
    resolved_at TIMESTAMPTZ,
    resolution_method VARCHAR(20),              -- 'search', 'apollo', 'manual'

    -- Error tracking
    error_count INT DEFAULT 0,
    last_error TEXT,

    -- Metadata
    extracted_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Deduplication
    UNIQUE(source, source_url)
);

-- Add error columns if table pre-exists without them
ALTER TABLE pending_signals ADD COLUMN IF NOT EXISTS error_count INT DEFAULT 0;
ALTER TABLE pending_signals ADD COLUMN IF NOT EXISTS last_error TEXT;

-- Update FK to ON DELETE SET NULL if it exists without it
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'pending_signals_company_id_fkey'
        AND table_name = 'pending_signals'
    ) THEN
        ALTER TABLE pending_signals DROP CONSTRAINT pending_signals_company_id_fkey;
        ALTER TABLE pending_signals
            ADD CONSTRAINT pending_signals_company_id_fkey
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL;
    END IF;
END $$;

-- Pending signals indexes
CREATE INDEX IF NOT EXISTS idx_pending_signals_unresolved
    ON pending_signals(created_at)
    WHERE company_id IS NULL;

CREATE INDEX IF NOT EXISTS idx_pending_signals_source
    ON pending_signals(source);

-- ============================================
-- 2. FIX SIGNALS DEDUP CONSTRAINT
-- ============================================

-- Delete duplicate signals keeping earliest per (company_name, signal_type, signal_date)
DELETE FROM signals
WHERE id NOT IN (
    SELECT DISTINCT ON (LOWER(company_name), signal_type, signal_date) id
    FROM signals
    ORDER BY LOWER(company_name), signal_type, signal_date, created_at ASC
);

-- Drop old per-article unique constraint if it exists
ALTER TABLE signals DROP CONSTRAINT IF EXISTS signals_source_source_url_key;

-- Add per-event dedup index
CREATE UNIQUE INDEX IF NOT EXISTS idx_signals_dedup
    ON signals (LOWER(company_name), signal_type, signal_date);

-- Keep source_url as a regular index for lookups
CREATE INDEX IF NOT EXISTS idx_signals_source_url ON signals(source_url);

-- ============================================
-- 3. COMPANIES DOMAIN UNIQUE INDEX
-- ============================================

-- Required for ON CONFLICT in atomic upsert_by_domain
CREATE UNIQUE INDEX IF NOT EXISTS idx_companies_domain_lower
    ON companies(LOWER(domain))
    WHERE domain IS NOT NULL;

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.10.0', 'Add pending_signals table for raw-first signal extraction pipeline')
ON CONFLICT DO NOTHING;
