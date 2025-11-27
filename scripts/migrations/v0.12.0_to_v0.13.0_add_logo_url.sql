-- Migration: v0.12.0 -> v0.13.0
-- Description: Add logo_url column to companies for external logo URLs
-- Date: 2025-11-26

ALTER TABLE companies ADD COLUMN IF NOT EXISTS logo_url TEXT;

UPDATE schema_version SET version = 'v0.13.0';
