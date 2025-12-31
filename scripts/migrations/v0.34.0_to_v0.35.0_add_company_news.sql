-- Migration: v0.34.0 to v0.35.0
-- Description: Add company news discovery tables and columns
-- Date: 2024-12-30

-- ============================================
-- ADD NEWS COLUMNS TO COMPANIES TABLE
-- ============================================

ALTER TABLE companies
ADD COLUMN IF NOT EXISTS news_status VARCHAR(20) DEFAULT NULL,  -- 'processing', 'completed', 'failed'
ADD COLUMN IF NOT EXISTS news_last_updated_at TIMESTAMPTZ,
ADD COLUMN IF NOT EXISTS news_error TEXT,
ADD COLUMN IF NOT EXISTS blog_url TEXT,  -- Discovered blog URL
ADD COLUMN IF NOT EXISTS news_requested_by_user_id UUID;  -- User who initiated news discovery (for LLM billing)

-- ============================================
-- CREATE COMPANY_NEWS TABLE
-- ============================================

CREATE TABLE IF NOT EXISTS company_news (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    published_date DATE,
    summary TEXT,              -- LLM-generated summary (~200 chars)
    summary_raw TEXT,          -- First 500 chars fallback if LLM fails
    discovered_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE(company_id, url)    -- Prevent duplicate articles
);

-- Index for fetching news by company
CREATE INDEX IF NOT EXISTS idx_company_news_company
ON company_news(company_id);

-- Index for ordering by date within company
CREATE INDEX IF NOT EXISTS idx_company_news_date
ON company_news(company_id, published_date DESC);

-- ============================================
-- CREATE NEWS_DISCOVERY_FAILURES TABLE (ADMIN)
-- ============================================

CREATE TABLE IF NOT EXISTS news_discovery_failures (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    domain TEXT NOT NULL,
    error_reason TEXT,  -- 'no_blog_found', 'crawl_failed', 'no_articles'
    attempted_paths TEXT[],  -- Paths we tried during discovery
    created_at TIMESTAMPTZ DEFAULT NOW(),
    resolved_at TIMESTAMPTZ,  -- Admin marks as resolved after fixing

    UNIQUE(company_id)  -- One failure record per company
);

-- Index for admin dashboard queries
CREATE INDEX IF NOT EXISTS idx_news_discovery_failures_unresolved
ON news_discovery_failures(created_at DESC)
WHERE resolved_at IS NULL;

-- ============================================
-- UPDATE SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.35.0', 'Add company news discovery tables and columns');
