-- Migration 003: add story_dimensions JSONB column to story_cards
-- Stores structured dimensions extracted by the intake LLM for semantic dataset matching.
-- NULL means the card was created before this feature (portal monitor cards, manual cards).

ALTER TABLE story_cards ADD COLUMN IF NOT EXISTS story_dimensions JSONB;
