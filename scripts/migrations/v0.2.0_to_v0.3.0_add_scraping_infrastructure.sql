-- Migration: v0.2.0 to v0.3.0
-- Description: Add scraping queue, notifications, and domain tracking
-- Date: 2025-01-13

-- ============================================
-- SCRAPING INFRASTRUCTURE
-- ============================================

-- Scraping queue table (track pending/in-progress scraping jobs)
CREATE TABLE scraping_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Queue metadata
    priority INTEGER NOT NULL,  -- 1=urgent (user waiting), 2=refresh (stale), 3=batch (scheduled)
    status VARCHAR(50) DEFAULT 'pending',  -- pending, in_progress, completed, failed

    -- Results (populated after scraping completes)
    jobs_found INTEGER,
    scraper_used VARCHAR(50),  -- greenhouse, lever, ashby, generic (set after completion)
    error_message TEXT,

    -- Retry logic
    attempts INTEGER DEFAULT 0,
    max_attempts INTEGER DEFAULT 3,
    next_retry_at TIMESTAMP,

    -- Timing
    queued_at TIMESTAMP DEFAULT NOW(),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for scraping queue
CREATE INDEX idx_scraping_queue_status ON scraping_queue(status);
CREATE INDEX idx_scraping_queue_priority ON scraping_queue(priority);
CREATE INDEX idx_scraping_queue_company ON scraping_queue(company_id);
CREATE INDEX idx_scraping_queue_status_priority ON scraping_queue(status, priority);

-- Update trigger for scraping_queue
CREATE TRIGGER update_scraping_queue_updated_at
    BEFORE UPDATE ON scraping_queue
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- NOTIFICATIONS
-- ============================================

-- Notifications table
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    -- Notification content
    type VARCHAR(50) NOT NULL,  -- scraping_complete, job_alert, etc.
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,

    -- Related entities
    company_id UUID REFERENCES companies(id),
    job_id UUID REFERENCES jobs(id),

    -- Metadata (JSONB for flexibility)
    metadata JSONB DEFAULT '{}'::JSONB,

    -- Status
    is_read BOOLEAN DEFAULT FALSE,
    read_at TIMESTAMP,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for notifications
CREATE INDEX idx_notifications_user_id ON notifications(user_id);
CREATE INDEX idx_notifications_user_unread ON notifications(user_id, is_read) WHERE is_read = FALSE;
CREATE INDEX idx_notifications_type ON notifications(type);
CREATE INDEX idx_notifications_created ON notifications(created_at DESC);

-- ============================================
-- COMPANIES TABLE UPDATES
-- ============================================

-- Add domain tracking and scraping metadata
ALTER TABLE companies ADD COLUMN domain VARCHAR(255);
ALTER TABLE companies ADD COLUMN scraper_last_error TEXT;

-- Indexes for new columns
CREATE INDEX idx_companies_domain ON companies(domain);
CREATE INDEX idx_companies_last_scraped ON companies(last_scraped_at);

-- ============================================
-- CELERY TABLES (PostgreSQL as broker)
-- ============================================

-- Celery task metadata (automatically created by Celery, but we define for clarity)
CREATE TABLE IF NOT EXISTS celery_taskmeta (
    id SERIAL PRIMARY KEY,
    task_id VARCHAR(255) UNIQUE NOT NULL,
    status VARCHAR(50),
    result BYTEA,
    date_done TIMESTAMP,
    traceback TEXT
);

CREATE TABLE IF NOT EXISTS celery_tasksetmeta (
    id SERIAL PRIMARY KEY,
    taskset_id VARCHAR(255) UNIQUE NOT NULL,
    result BYTEA,
    date_done TIMESTAMP
);

-- Indexes for Celery tables
CREATE INDEX idx_celery_taskmeta_task_id ON celery_taskmeta(task_id);
CREATE INDEX idx_celery_tasksetmeta_taskset_id ON celery_tasksetmeta(taskset_id);

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

-- Register new schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.3.0', 'Add scraping infrastructure: queue, notifications, domain tracking');

-- ============================================
-- VERIFICATION
-- ============================================

-- Display migration result
SELECT 'Migration v0.2.0 → v0.3.0 completed successfully!' as result;

-- Summary of new tables
SELECT
    tablename,
    schemaname
FROM pg_tables
WHERE schemaname = 'public'
    AND tablename IN ('scraping_queue', 'notifications', 'celery_taskmeta', 'celery_tasksetmeta')
ORDER BY tablename;
