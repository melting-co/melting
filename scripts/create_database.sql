-- Melting.io Database Schema
-- Creates all tables for the job search automation platform
-- Run this script to initialize a fresh database
--
-- Schema Version: v0.1.0
-- Last Updated: 2025-01-12
--
-- Version History:
-- v0.1.0 - Initial schema with users table and authentication
--
-- NOTE: This file represents the CURRENT state of the database schema.
-- For production database upgrades, see scripts/migrations/ directory.
-- For test database setup, this file is run directly (not migrations).

-- ============================================
-- EXTENSIONS
-- ============================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================
-- SCHEMA VERSION TRACKING
-- ============================================

-- Schema version tracking table
CREATE TABLE IF NOT EXISTS schema_version (
    id SERIAL PRIMARY KEY,
    version VARCHAR(20) NOT NULL,
    applied_at TIMESTAMP DEFAULT NOW(),
    description TEXT
);

-- ============================================
-- USERS AND AUTHENTICATION
-- ============================================

-- Users table (single-tenant MVP, no organizations)
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(255) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,

    -- Account status
    is_active BOOLEAN DEFAULT TRUE,
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP,

    -- Resume data (S3 URLs stored here, text for search)
    resume_text TEXT,
    resume_file_url TEXT,  -- S3 URL: s3://melting-resumes/users/{user_id}/resume.pdf
    resume_file_name VARCHAR(255),
    resume_uploaded_at TIMESTAMP,

    -- Preferences (JSONB for flexibility)
    skills JSONB DEFAULT '[]'::JSONB,
    preferences JSONB DEFAULT '{}'::JSONB,

    -- Timestamps
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    last_login TIMESTAMP
);

-- ============================================
-- INDEXES
-- ============================================

-- Users indexes
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_active ON users(is_active) WHERE is_active = TRUE;

-- ============================================
-- FUNCTIONS AND TRIGGERS
-- ============================================

-- Update updated_at timestamp automatically
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger for users table
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================
-- SCHEMA VERSION REGISTRATION
-- ============================================

-- Register current schema version
INSERT INTO schema_version (version, description)
VALUES ('v0.1.0', 'Initial schema with users table and authentication')
ON CONFLICT DO NOTHING;

-- ============================================
-- VERIFICATION
-- ============================================

-- Display current schema version
SELECT 'Database schema created successfully!' as result;
SELECT 'Current schema version: ' || version || ' (' || description || ')' as schema_info
FROM schema_version
ORDER BY applied_at DESC
LIMIT 1;

-- Summary of created tables
SELECT
    tablename,
    schemaname
FROM pg_tables
WHERE schemaname = 'public'
    AND tablename IN ('users', 'schema_version')
ORDER BY tablename;
