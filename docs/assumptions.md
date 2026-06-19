# Assumptions

Decisions made without explicit specification, documented so they can be revisited.

## A1 — No Temporal in Phase 0–2

**Assumption**: A PostgreSQL-backed state machine + FastAPI background tasks is sufficient for Phase 0–2 with a small editorial team.

**Rationale**: Temporal adds real operational complexity (separate cluster, versioning discipline, replay semantics). For fewer than 50 concurrent story workflows, a simple status column + audit events + retry logic is easier to debug.

**Trigger to revisit**: If a story workflow spans more than 24 hours and involves more than 3 async background steps, add Temporal in Phase 3.

## A2 — Local filesystem for object storage in dev

**Assumption**: Datasets and source snapshots are stored in `./storage/` locally. `STORAGE_BACKEND=s3` switches to S3-compatible storage.

**Rationale**: Eliminates MinIO setup for initial development. The storage URI is opaque to the rest of the system.

## A3 — Auth stub in Phase 0–1

**Assumption**: `reviewer_id` is a plain string passed by the client. No authentication middleware.

**Rationale**: Phase 0 is local-only. RBAC + JWT added in Phase 2 when multi-user editing begins.

## A4 — CNA RSS as primary intake source

**Assumption**: `https://www.cna.com.tw/rss/cat_aall.aspx` is used as the default intake source. The CNA internal API connector is a placeholder until credentials are provided.

## A5 — Vega-Lite as canonical chart format

**Assumption**: All chart specs are Vega-Lite JSON. `vl-convert` renders them server-side to SVG/PNG.

**Rationale**: Vega-Lite is declarative (no arbitrary JS), reproducible, and widely supported. Observable Plot is the fallback if Vega-Lite proves limiting for specific chart types.

## A6 — Google Sheets as review workspace only

**Assumption**: Sheets is used for editorial review and minor corrections. The `DatasetVersion` in PostgreSQL + object storage remains the source of truth. Changes in Sheets do not automatically update the canonical dataset (a human must re-import the corrected CSV).

## A7 — Chart type priority order

Ported from live-chart: `line > bar > area > treemap > slope > choropleth_map > scatter > stacked_bar > dot_plot > histogram > grouped_bar > percent_stacked_bar > pie > number_card`.

`number_card` is excluded from `alternative_chart_types` (only valid as primary recommendation).
