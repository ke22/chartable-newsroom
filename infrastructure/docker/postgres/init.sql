-- Chartable Newsroom — initial PostgreSQL schema
-- Run automatically on first `docker compose up`

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ── Enums ────────────────────────────────────────────────────────────────────

CREATE TYPE story_status AS ENUM (
  'DISCOVERED',
  'ENRICHED',
  'QUALIFICATION_PENDING',
  'QUALIFIED',
  'SHORTLISTED',
  'AWAITING_EDITORIAL_REVIEW',
  'APPROVED_FOR_PRODUCTION',
  'DATA_COLLECTION_IN_PROGRESS',
  'DATA_READY',
  'DATA_QA_FAILED',
  'CHART_DRAFT_READY',
  'AWAITING_PUBLISH_APPROVAL',
  'PUBLISHED',
  'STALE',
  'CORRECTION_PENDING',
  'RETIRED',
  'REJECTED',
  'BLOCKED_FOR_MISSING_DATA',
  'REVISION_REQUIRED'
);

CREATE TYPE evidence_verdict AS ENUM (
  'QUALIFIED',
  'NEEDS_MORE_EVIDENCE',
  'UNSUITABLE_FOR_CHARTING',
  'HIGH_RISK'
);

CREATE TYPE dataset_status AS ENUM (
  'PENDING',
  'QA_PASSED',
  'QA_FAILED',
  'ARCHIVED'
);

CREATE TYPE approval_decision AS ENUM (
  'APPROVED',
  'REJECTED',
  'REVISION_REQUESTED',
  'RETURNED_FOR_MORE_EVIDENCE'
);

CREATE TYPE publication_status AS ENUM (
  'DRAFT',
  'PUBLISHED',
  'UNPUBLISHED',
  'CORRECTION_PENDING'
);

CREATE TYPE actor_type AS ENUM ('human', 'agent', 'system');

-- ── source_documents ─────────────────────────────────────────────────────────

CREATE TABLE source_documents (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source_type   TEXT NOT NULL,              -- rss | api | upload | manual
  source_name   TEXT NOT NULL,
  url           TEXT,
  retrieved_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  published_at  TIMESTAMPTZ,
  content_hash  TEXT,                       -- SHA-256 for dedup
  license_notes TEXT,
  raw_content_location TEXT,               -- object storage URI
  metadata_json JSONB NOT NULL DEFAULT '{}'
);

CREATE UNIQUE INDEX idx_source_documents_hash ON source_documents (content_hash) WHERE content_hash IS NOT NULL;

-- ── story_cards ───────────────────────────────────────────────────────────────

CREATE TABLE story_cards (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title                TEXT NOT NULL,
  summary              TEXT,
  event_date           DATE,
  discovered_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  source_document_ids  UUID[] NOT NULL DEFAULT '{}',
  entities             JSONB NOT NULL DEFAULT '[]',   -- [{name, type}]
  locations            JSONB NOT NULL DEFAULT '[]',
  numeric_claims       JSONB NOT NULL DEFAULT '[]',   -- [{value, unit, context}]
  story_question       TEXT,
  news_relevance_score NUMERIC(4,3),
  trend_signal_score   NUMERIC(4,3),
  status               story_status NOT NULL DEFAULT 'DISCOVERED',
  created_by           TEXT NOT NULL DEFAULT 'system',
  updated_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_story_cards_status ON story_cards (status);
CREATE INDEX idx_story_cards_discovered_at ON story_cards (discovered_at DESC);

-- data validation columns (two-axis state model: story status ⊥ data status)
ALTER TABLE story_cards ADD COLUMN IF NOT EXISTS data_status TEXT;
ALTER TABLE story_cards ADD COLUMN IF NOT EXISTS data_source_url TEXT;
ALTER TABLE story_cards ADD COLUMN IF NOT EXISTS story_dimensions JSONB;

-- ── claims ────────────────────────────────────────────────────────────────────

CREATE TABLE claims (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  story_card_id       UUID NOT NULL REFERENCES story_cards (id) ON DELETE CASCADE,
  claim_text          TEXT NOT NULL,
  claim_type          TEXT,               -- quantitative | comparative | temporal
  value               NUMERIC,
  unit                TEXT,
  time_period         TEXT,
  geography           TEXT,
  denominator         TEXT,
  source_document_id  UUID REFERENCES source_documents (id),
  verification_status TEXT DEFAULT 'unverified',
  confidence_score    NUMERIC(4,3)
);

-- ── evidence_packets ──────────────────────────────────────────────────────────

CREATE TABLE evidence_packets (
  id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  story_card_id           UUID NOT NULL REFERENCES story_cards (id) ON DELETE CASCADE,
  primary_source_url      TEXT,
  source_type             TEXT,
  source_credibility_score NUMERIC(4,3),
  data_definition         TEXT,
  methodology_note        TEXT,
  time_range              TEXT,
  geographic_scope        TEXT,
  unit                    TEXT,
  denominator             TEXT,
  known_limitations       TEXT[],
  reproducibility_status  TEXT,
  rights_status           TEXT,
  verdict                 evidence_verdict,
  risk_flags              TEXT[],
  created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── datasets ──────────────────────────────────────────────────────────────────

CREATE TABLE datasets (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name                TEXT NOT NULL,
  description         TEXT,
  canonical_source_url TEXT,
  license             TEXT,
  owner               TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE dataset_versions (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  dataset_id          UUID NOT NULL REFERENCES datasets (id),
  version_number      TEXT NOT NULL,
  source_retrieved_at TIMESTAMPTZ,
  schema_json         JSONB NOT NULL DEFAULT '{}',
  row_count           INTEGER,
  checksum            TEXT,
  storage_uri         TEXT,
  source_snapshot_uri TEXT,
  data_contract_json  JSONB NOT NULL DEFAULT '{}',
  qa_report_json      JSONB NOT NULL DEFAULT '{}',
  status              dataset_status NOT NULL DEFAULT 'PENDING',
  created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (dataset_id, version_number)
);

-- ── chart_briefs ──────────────────────────────────────────────────────────────

CREATE TABLE chart_briefs (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  story_card_id        UUID NOT NULL REFERENCES story_cards (id),
  dataset_version_id   UUID REFERENCES dataset_versions (id),
  core_question        TEXT NOT NULL,
  reader_takeaway      TEXT,
  primary_chart_type   TEXT NOT NULL,
  alternative_chart_types TEXT[] NOT NULL DEFAULT '{}',
  editorial_angle      TEXT,
  notes                TEXT,
  risk_note            TEXT,
  status               TEXT NOT NULL DEFAULT 'draft',
  created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── chart_specs ───────────────────────────────────────────────────────────────

CREATE TABLE chart_specs (
  id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  chart_brief_id       UUID NOT NULL REFERENCES chart_briefs (id),
  renderer_type        TEXT NOT NULL DEFAULT 'vega-lite',
  spec_json            JSONB NOT NULL,
  design_token_version TEXT,
  title                TEXT NOT NULL,
  subtitle             TEXT,
  source_note          TEXT NOT NULL,
  methodology_note     TEXT,
  alt_text             TEXT,
  status               TEXT NOT NULL DEFAULT 'draft',
  created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ── approvals ────────────────────────────────────────────────────────────────

CREATE TABLE approvals (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  entity_type    TEXT NOT NULL,
  entity_id      UUID NOT NULL,
  approval_stage TEXT NOT NULL,
  decision       approval_decision NOT NULL,
  reviewer_id    TEXT NOT NULL,
  comment        TEXT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_approvals_entity ON approvals (entity_type, entity_id);

-- ── publications ──────────────────────────────────────────────────────────────

CREATE TABLE publications (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  chart_spec_id   UUID NOT NULL REFERENCES chart_specs (id),
  embed_url       TEXT,
  cms_destination TEXT,
  published_at    TIMESTAMPTZ,
  published_by    TEXT,
  status          publication_status NOT NULL DEFAULT 'DRAFT',
  version         INTEGER NOT NULL DEFAULT 1,
  correction_note TEXT
);

-- ── dataset_signals ───────────────────────────────────────────────────────────
-- Represents a confirmed dataset update detected by the portal monitor (lane C).
-- Distinct from Story Card: a signal becomes a story only when newsworthy.

CREATE TABLE dataset_signals (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  portal_key      TEXT NOT NULL,
  dataset_title   TEXT,
  source_url      TEXT NOT NULL,
  detected_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  dataset_summary JSONB,
  story_card_id   UUID REFERENCES story_cards (id),
  CONSTRAINT uq_dataset_signals_portal_url UNIQUE (portal_key, source_url)
);

CREATE INDEX idx_dataset_signals_portal_key ON dataset_signals (portal_key);
CREATE INDEX idx_dataset_signals_story_card ON dataset_signals (story_card_id);

-- ── audit_events ──────────────────────────────────────────────────────────────

CREATE TABLE audit_events (
  id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  entity_type  TEXT NOT NULL,
  entity_id    UUID NOT NULL,
  event_type   TEXT NOT NULL,
  actor_type   actor_type NOT NULL DEFAULT 'system',
  actor_id     TEXT,
  payload_json JSONB NOT NULL DEFAULT '{}',
  created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_events_entity ON audit_events (entity_type, entity_id);
CREATE INDEX idx_audit_events_created_at ON audit_events (created_at DESC);
