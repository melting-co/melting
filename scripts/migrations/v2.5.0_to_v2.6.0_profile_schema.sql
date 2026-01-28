-- Migration: v2.5.0 to v2.6.0
-- Description: Migrate profile JSONB fields to new schema for AI-assisted onboarding
--
-- Field mapping:
-- - summary -> background (narrative arc)
-- - skills -> top_skills
-- - target_titles -> target_roles
-- - salary_min -> min_salary
-- - location_preferences -> locations
-- - preferred_stages -> company_stages
-- - preferred_sizes -> company_sizes
-- - preferred_industries -> industries
-- - email_tone -> tone
-- - passions -> (deprecated, manually merge into goals/values)
-- - NEW: work_history, pitch, differentiators, function, seniority

-- Migrate profile JSONB fields to new schema
UPDATE users
SET profile = jsonb_build_object(
    -- WHO (identity)
    'background', profile->>'summary',
    'work_history', NULL,  -- New field, needs to be extracted from resume
    'top_skills', COALESCE(profile->'skills', '[]'::jsonb),
    'experience_years', (profile->>'experience_years')::int,
    'seniority', profile->>'seniority',
    'function', profile->>'function',

    -- WHAT (targets)
    'target_roles', COALESCE(profile->'target_titles', profile->'target_roles', '[]'::jsonb),
    'min_salary', COALESCE((profile->>'salary_min')::int, (profile->>'min_salary')::int),
    'remote_preference', profile->>'remote_preference',
    'locations', COALESCE(profile->'location_preferences', profile->'locations', '[]'::jsonb),
    'company_stages', COALESCE(profile->'preferred_stages', profile->'company_stages', '[]'::jsonb),
    'company_sizes', COALESCE(profile->'preferred_sizes', profile->'company_sizes', '[]'::jsonb),
    'industries', COALESCE(profile->'preferred_industries', profile->'industries', '[]'::jsonb),

    -- HOW (outreach)
    'pitch', profile->>'pitch',  -- New field, may already exist for some users
    'differentiators', COALESCE(profile->'differentiators', '[]'::jsonb),  -- New field
    'tone', COALESCE(profile->>'email_tone', profile->>'tone'),

    -- WHY (motivation)
    'goals', COALESCE(profile->'goals', '[]'::jsonb),
    'values', COALESCE(profile->'values', '[]'::jsonb),

    -- Metadata
    'last_edited_at', COALESCE(profile->>'last_edited_at', NOW()::text)
)
WHERE profile IS NOT NULL;

-- Register migration
INSERT INTO schema_migrations (version, description)
VALUES ('2.6.0', 'Migrate profile JSONB fields to new schema for AI-assisted onboarding')
ON CONFLICT (version) DO NOTHING;
