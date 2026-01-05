-- Migration: v0.38.0 to v0.39.0
-- Add hunt_results table for persisting job and contact matches from hunt agent
--
-- This table stores the results of each hunt session, enabling:
-- - Results to survive page refresh
-- - Agent to load previous matches for follow-up conversations
-- - Conversation linking for follow-up chat

CREATE TABLE hunt_results (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,

    -- Match results (JSONB arrays)
    -- job_matches: [{"job_id": "uuid", "title": "...", "reason": "..."}]
    -- contact_matches: [{"contact_id": "uuid", "name": "...", "title": "...", "reason": "..."}]
    job_matches JSONB NOT NULL DEFAULT '[]',
    contact_matches JSONB NOT NULL DEFAULT '[]',

    -- Link to conversation (set on first follow-up)
    conversation_id TEXT REFERENCES agent_conversations(id) ON DELETE SET NULL,

    -- Timestamps
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- One active hunt result per user per company
    UNIQUE(user_id, company_id)
);

-- Index for fast lookups
CREATE INDEX idx_hunt_results_user_company ON hunt_results(user_id, company_id);
