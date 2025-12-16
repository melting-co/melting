-- Migration: v0.23.0 to v0.24.0
-- Description: Add handled column to email_messages for reply tracking
-- Date: 2025-12-16

-- Add handled column to email_messages for received message tracking
-- When user replies to a received message, it gets marked as handled
-- Handled messages are hidden from the "Received" tab in the UI
ALTER TABLE email_messages ADD COLUMN IF NOT EXISTS handled BOOLEAN DEFAULT FALSE;
