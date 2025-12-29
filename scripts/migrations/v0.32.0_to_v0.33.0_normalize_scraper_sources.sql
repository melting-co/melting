-- Migration: v0.32.0 to v0.33.0
-- Description: Normalize scraper_source values to standard set
-- Valid sources: greenhouse, lever, ashby, yc, dover, company_site

-- Normalize legacy source values to 'company_site'
UPDATE jobs
SET scraper_source = 'company_site'
WHERE scraper_source IN ('career_page_scrape', 'playwright', 'career_page', 'generic');

-- Register schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.33.0', 'Normalize scraper_source values to standard set');
