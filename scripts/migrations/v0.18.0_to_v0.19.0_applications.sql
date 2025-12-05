-- Migration: v0.18.0 to v0.19.0
-- Description: Add applications table for waitlist/invite system and temp_password_expires_at to users
-- Date: 2025-12-05

-- ============================================
-- STEP 1: Add temp_password_expires_at to users
-- ============================================

-- Column for tracking temporary password expiration (7 days from creation)
-- When NOT NULL, user needs to complete profile and set new password
ALTER TABLE users
    ADD COLUMN temp_password_expires_at TIMESTAMP;

-- ============================================
-- STEP 2: Create applications table
-- ============================================

CREATE TABLE applications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    linkedin_url VARCHAR(500),
    why_join TEXT NOT NULL,
    current_activities TEXT NOT NULL,
    background TEXT NOT NULL,
    looking_for TEXT NOT NULL,
    job_search_process TEXT NOT NULL,
    job_priorities TEXT NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'waitlisted')),
    reviewed_at TIMESTAMP,
    reviewed_by UUID REFERENCES users(id) ON DELETE SET NULL,
    admin_notes TEXT,
    ip_address VARCHAR(45),  -- IPv4 or IPv6, for fraud detection
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- ============================================
-- STEP 3: Create indexes for applications
-- ============================================

CREATE INDEX idx_applications_email ON applications(email);
CREATE INDEX idx_applications_status ON applications(status);
CREATE INDEX idx_applications_ip_address ON applications(ip_address);
CREATE INDEX idx_applications_created_at ON applications(created_at DESC);

-- ============================================
-- STEP 4: Update schema version
-- ============================================

INSERT INTO schema_version (version, description)
VALUES ('v0.19.0', 'Add applications table for waitlist/invite system and temp_password_expires_at to users');
