-- Migration: v0.9.0 to v0.10.0
-- Description: Add agent conversations and messages tables for AI agents
-- Created: 2025-11-25

-- ============================================
-- AGENT CONVERSATIONS
-- ============================================

-- Agent Conversations table
CREATE TABLE agent_conversations (
    id TEXT PRIMARY KEY,                    -- ULID format: cnv_01HXY...
    company_id UUID REFERENCES companies(id) ON DELETE CASCADE,  -- Context entity (nullable)
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    agent_type TEXT NOT NULL,               -- 'company_expert', 'lead_gen', etc.
    title TEXT,                             -- Auto-generated or user-set
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'
);

-- Agent Messages table
CREATE TABLE agent_messages (
    id SERIAL PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES agent_conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,                     -- 'user', 'assistant', 'tool', 'system'
    content TEXT NOT NULL,
    sequence_number INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'             -- Stores tool_calls, tool_call_id, name
);

-- Indexes for agent_conversations
CREATE INDEX idx_agent_conversations_user_id ON agent_conversations(user_id);
CREATE INDEX idx_agent_conversations_company_id ON agent_conversations(company_id);
CREATE INDEX idx_agent_conversations_agent_type ON agent_conversations(agent_type);
CREATE INDEX idx_agent_conversations_updated ON agent_conversations(updated_at DESC);

-- Indexes for agent_messages
CREATE INDEX idx_agent_messages_conversation_id ON agent_messages(conversation_id);
CREATE INDEX idx_agent_messages_sequence ON agent_messages(conversation_id, sequence_number DESC);

-- Update trigger for agent_conversations
CREATE TRIGGER update_agent_conversations_updated_at
    BEFORE UPDATE ON agent_conversations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- SCHEMA VERSION UPDATE
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.10.0', 'Add agent conversations and messages tables for AI agents');
