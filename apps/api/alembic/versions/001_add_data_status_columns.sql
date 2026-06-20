-- Migration 001: Add data_status and data_source_url to story_cards
-- Apply to existing databases: psql $DATABASE_URL -f this_file.sql

ALTER TABLE story_cards ADD COLUMN IF NOT EXISTS data_status TEXT;
ALTER TABLE story_cards ADD COLUMN IF NOT EXISTS data_source_url TEXT;
-- Existing rows will have data_status = NULL (DATA_UNKNOWN semantics)
