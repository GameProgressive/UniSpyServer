-- Run once on existing installations after publishers.sql.
-- Existing catalog rows are already in the original client format.
ALTER TABLE activision.th_assets
    ADD COLUMN IF NOT EXISTS thug2_plain BOOLEAN NOT NULL DEFAULT FALSE;
