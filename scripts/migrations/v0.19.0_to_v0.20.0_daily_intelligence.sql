-- Migration: v0.19.0 to v0.20.0
-- Description: Add daily intelligence pipeline tables
-- Date: 2025-12-11

-- ============================================
-- ENRICHMENT QUEUE TABLE
-- ============================================
-- Queue for companies discovered from external sources (startups.gallery, etc.)
-- to be enriched via Apollo and have jobs discovered

CREATE TABLE enrichment_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Company info
    company_name VARCHAR(255) NOT NULL,
    company_domain VARCHAR(255),
    profile_url VARCHAR(500),

    -- Source metadata
    sources TEXT[],  -- ['startups_gallery_news', 'startups_gallery_jobs', 'techcrunch']
    source_data JSONB DEFAULT '{}',

    -- Processing state
    status VARCHAR(50) DEFAULT 'pending',  -- pending, processing, completed, failed, skipped
    retry_count INT DEFAULT 0,

    -- Results
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,
    jobs_found INT,
    error_message TEXT,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    started_at TIMESTAMP,
    completed_at TIMESTAMP
);

-- Indexes for enrichment_queue
CREATE INDEX idx_enrichment_queue_status ON enrichment_queue(status);
CREATE INDEX idx_enrichment_queue_domain ON enrichment_queue(company_domain);
CREATE INDEX idx_enrichment_queue_created_at ON enrichment_queue(created_at DESC);
CREATE INDEX idx_enrichment_queue_status_created ON enrichment_queue(status, created_at);

-- Unique index to prevent duplicate companies on the same day (expression-based)
CREATE UNIQUE INDEX idx_enrichment_queue_domain_date ON enrichment_queue(company_domain, (created_at::date))
    WHERE company_domain IS NOT NULL;

-- ============================================
-- SCRAPER STATE TABLE
-- ============================================
-- Track last successful run time for each scraper to enable incremental scraping

CREATE TABLE scraper_state (
    scraper_name VARCHAR(100) PRIMARY KEY,

    -- Last successful run
    last_successful_run_at TIMESTAMP,

    -- Stats from last run
    items_processed INT DEFAULT 0,
    items_queued INT DEFAULT 0,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Insert initial state for startups_gallery scraper (24 hours ago to process today's items)
INSERT INTO scraper_state (scraper_name, last_successful_run_at, items_processed)
VALUES ('startups_gallery', NOW() - INTERVAL '1 day', 0);

-- ============================================
-- DAILY INTELLIGENCE REPORTS TABLE
-- ============================================
-- Store daily summary reports for dashboard display

CREATE TABLE daily_intelligence_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Report metadata
    report_date DATE NOT NULL UNIQUE,

    -- Stats
    companies_scraped INT NOT NULL DEFAULT 0,
    companies_matched INT NOT NULL DEFAULT 0,
    companies_enriched INT NOT NULL DEFAULT 0,
    jobs_discovered INT NOT NULL DEFAULT 0,

    -- Data
    companies JSONB DEFAULT '[]',

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for daily_intelligence_reports
CREATE INDEX idx_daily_intelligence_reports_date ON daily_intelligence_reports(report_date DESC);

-- ============================================
-- UPDATE TRIGGERS
-- ============================================

-- Update trigger for scraper_state
CREATE TRIGGER update_scraper_state_updated_at
    BEFORE UPDATE ON scraper_state
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Update trigger for daily_intelligence_reports
CREATE TRIGGER update_daily_intelligence_reports_updated_at
    BEFORE UPDATE ON daily_intelligence_reports
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- SCHEMA VERSION
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.20.0', 'Add daily intelligence pipeline tables (enrichment_queue, scraper_state, daily_intelligence_reports)');
