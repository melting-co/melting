-- Migration: v2.10.0 to v2.11.0
-- Description: Add alternative_sources and discovery rate limiting
-- Date: 2026-03-05
--
-- Changes:
-- 1. Add alternative_sources column to companies for fallback URLs
-- 2. Add discovery rate limiting (max 3 per 24 hours)

-- ============================================
-- 1. ADD ALTERNATIVE_SOURCES COLUMN
-- ============================================

ALTER TABLE companies ADD COLUMN IF NOT EXISTS alternative_sources TEXT[];

-- ============================================
-- 2. ADD DISCOVERY RATE LIMITING
-- ============================================

ALTER TABLE companies ADD COLUMN IF NOT EXISTS jobs_discovery_count INT DEFAULT 0;
ALTER TABLE companies ADD COLUMN IF NOT EXISTS jobs_discovery_reset_at TIMESTAMPTZ;

-- ============================================
-- REGISTER MIGRATION
-- ============================================

INSERT INTO schema_migrations (version, description)
VALUES ('2.11.0', 'Add alternative_sources and discovery rate limiting')
ON CONFLICT DO NOTHING;
