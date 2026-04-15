-- Migration: v2.16.0 to v2.17.0
-- Description: Add agent chat tables (chat_sessions, chat_messages, agent_runs)
--              Add credit_balance_cents to users for AI Studio spend tracking
--              Add platform_credits table for global credit balance tracking
-- Date: 2026-04-12

-- credit_balance_cents: every user gets $5.00 (500 cents) on creation.
-- DEFAULT 500 backfills existing rows. Agent chat is new so no prior spend exists.
ALTER TABLE users ADD COLUMN IF NOT EXISTS credit_balance_cents INTEGER NOT NULL DEFAULT 500;

-- chat_sessions
CREATE TABLE chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'archived')),
    model VARCHAR(100) NOT NULL DEFAULT 'claude-sonnet-4-6',
    ma_agent_id VARCHAR(100),
    ma_session_id VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_chat_sessions_user_status ON chat_sessions(user_id, status);
CREATE INDEX idx_chat_sessions_user_updated ON chat_sessions(user_id, updated_at DESC);

CREATE TRIGGER update_chat_sessions_updated_at
    BEFORE UPDATE ON chat_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- agent_runs (must be created before chat_messages due to FK)
CREATE TABLE agent_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_id UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    company_id UUID REFERENCES companies(id) ON DELETE SET NULL,
    ma_session_id VARCHAR(100),
    type VARCHAR(20) NOT NULL DEFAULT 'chat'
        CHECK (type IN ('chat', 'workflow')),
    status VARCHAR(20) NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'review_pending', 'completed', 'failed', 'cancelled', 'interrupted')),
    workflow_name VARCHAR(100),
    workflow_params JSONB,
    review_items JSONB,
    model VARCHAR(100) NOT NULL,
    error TEXT,
    retry_count INTEGER DEFAULT 0,
    total_input_tokens INTEGER DEFAULT 0,
    total_output_tokens INTEGER DEFAULT 0,
    total_cost_cents NUMERIC(10, 4) DEFAULT 0,
    tool_call_count INTEGER DEFAULT 0,
    session_hours NUMERIC(6, 4) DEFAULT 0,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_agent_runs_user_status ON agent_runs(user_id, status);
CREATE INDEX idx_agent_runs_user_active ON agent_runs(user_id)
    WHERE status IN ('running', 'review_pending');
CREATE INDEX idx_agent_runs_session ON agent_runs(session_id);
CREATE INDEX idx_agent_runs_company ON agent_runs(company_id) WHERE company_id IS NOT NULL;

CREATE TRIGGER update_agent_runs_updated_at
    BEFORE UPDATE ON agent_runs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- chat_messages (after agent_runs for FK)
CREATE TABLE chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    agent_run_id UUID REFERENCES agent_runs(id) ON DELETE SET NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT,
    tool_calls JSONB,
    tool_results JSONB,
    model VARCHAR(100),
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost_cents NUMERIC(10, 4),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_chat_messages_session ON chat_messages(session_id, created_at);
CREATE INDEX idx_chat_messages_run ON chat_messages(agent_run_id);

-- platform_credits: single-row table for global credit balance
CREATE TABLE IF NOT EXISTS platform_credits (
    id INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    balance_cents INTEGER NOT NULL DEFAULT 0,
    initial_balance_cents INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO platform_credits (id, balance_cents, initial_balance_cents)
VALUES (1, 0, 0)
ON CONFLICT (id) DO NOTHING;
