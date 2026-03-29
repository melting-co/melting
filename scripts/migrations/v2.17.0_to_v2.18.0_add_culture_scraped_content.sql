-- Migration: Add culture_scraped_content column to companies
-- Stores raw scraped page content from company websites for culture analysis

ALTER TABLE companies ADD COLUMN IF NOT EXISTS culture_scraped_content JSONB;
