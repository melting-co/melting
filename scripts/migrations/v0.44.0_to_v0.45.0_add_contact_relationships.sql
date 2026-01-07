-- Migration: v0.44.0 to v0.45.0
-- Description: Add contact_relationships table for user-specific contact metadata
--
-- Changes:
-- 1. Create contact_relationships table (notes, tags, how_we_met, can_refer_me, is_starred)
-- 2. Migrate any existing notes from sequence_enrollments to contact_relationships
-- 3. Drop notes column from sequence_enrollments (deprecated - moved to contact_relationships)
--
-- Rationale: sequence_enrollments.notes was per-sequence, per-contact. Users wanted
-- relationship notes that persist across all sequences for a contact.

-- Step 1: Create contact_relationships table
CREATE TABLE contact_relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id UUID NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,

    -- Relationship metadata
    notes TEXT,
    tags TEXT[] DEFAULT '{}',  -- e.g., ['warm intro', 'met at conference']
    how_we_met TEXT,
    can_refer_me BOOLEAN DEFAULT FALSE,
    is_starred BOOLEAN DEFAULT FALSE,

    -- Timestamps
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    -- One relationship per user per contact
    UNIQUE(user_id, contact_id)
);

-- Step 2: Create indexes
CREATE INDEX idx_contact_relationships_user_id ON contact_relationships(user_id);
CREATE INDEX idx_contact_relationships_contact_id ON contact_relationships(contact_id);
CREATE INDEX idx_contact_relationships_starred ON contact_relationships(user_id, is_starred)
    WHERE is_starred = TRUE;
CREATE INDEX idx_contact_relationships_can_refer ON contact_relationships(user_id, can_refer_me)
    WHERE can_refer_me = TRUE;

-- Step 3: Create update trigger
CREATE TRIGGER update_contact_relationships_updated_at
    BEFORE UPDATE ON contact_relationships
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Step 4: Migrate notes from sequence_enrollments to contact_relationships (if column exists)
-- This handles the case where the v0.44.0 migration ran and added the notes column
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'sequence_enrollments' AND column_name = 'notes'
    ) THEN
        INSERT INTO contact_relationships (user_id, contact_id, notes, created_at, updated_at)
        SELECT DISTINCT
            s.user_id,
            e.contact_id,
            e.notes,
            NOW(),
            NOW()
        FROM sequence_enrollments e
        JOIN company_sequences s ON e.sequence_id = s.id
        WHERE e.notes IS NOT NULL AND e.notes != ''
        ON CONFLICT (user_id, contact_id) DO UPDATE SET
            notes = EXCLUDED.notes,
            updated_at = NOW();
    END IF;
END $$;

-- Step 5: Drop notes column from sequence_enrollments (deprecated)
ALTER TABLE sequence_enrollments DROP COLUMN IF EXISTS notes;
