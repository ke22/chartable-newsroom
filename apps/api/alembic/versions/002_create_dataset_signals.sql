-- Migration 002: Create dataset_signals table
-- Apply to existing databases: psql $DATABASE_URL -f this_file.sql

CREATE TABLE IF NOT EXISTS dataset_signals (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  portal_key      TEXT NOT NULL,
  dataset_title   TEXT,
  source_url      TEXT NOT NULL,
  detected_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  dataset_summary JSONB,
  story_card_id   UUID REFERENCES story_cards (id),
  CONSTRAINT uq_dataset_signals_portal_url UNIQUE (portal_key, source_url)
);

CREATE INDEX IF NOT EXISTS idx_dataset_signals_portal_key ON dataset_signals (portal_key);
CREATE INDEX IF NOT EXISTS idx_dataset_signals_story_card ON dataset_signals (story_card_id);
