# Story Lifecycle State Machine

## States

```
DISCOVERED
  └─enrich_complete──────────→ ENRICHED
      └─qualification_started─→ QUALIFICATION_PENDING
            ├─qualified────────→ QUALIFIED
            │   └─shortlisted──→ SHORTLISTED
            │       └─sent_for_review─→ AWAITING_EDITORIAL_REVIEW
            │                          ├─editorial_approved─→ APPROVED_FOR_PRODUCTION
            │                          │   └─data_collection_started─→ DATA_COLLECTION_IN_PROGRESS
            │                          │       └─data_ready──→ DATA_READY
            │                          │           ├─qa_passed─→ CHART_DRAFT_READY
            │                          │           │   └─publish_approved─→ AWAITING_PUBLISH_APPROVAL
            │                          │           │       └─published─→ PUBLISHED
            │                          │           │           ├─source_updated─→ STALE
            │                          │           │           └─correction_needed─→ CORRECTION_PENDING
            │                          │           └─qa_failed──→ DATA_QA_FAILED
            │                          └─return_for_evidence─→ QUALIFICATION_PENDING (restart)
            └─rejected──→ REJECTED (any gate can reject)
```

## Exit paths (non-happy paths)

| From | Event | To |
|---|---|---|
| `QUALIFICATION_PENDING` | `rejected` | `REJECTED` |
| `QUALIFIED` | `rejected` | `REJECTED` |
| `AWAITING_EDITORIAL_REVIEW` | `rejected` | `REJECTED` |
| `AWAITING_EDITORIAL_REVIEW` | `return_for_evidence` | `QUALIFICATION_PENDING` |
| `APPROVED_FOR_PRODUCTION` | `missing_data` | `BLOCKED_FOR_MISSING_DATA` |
| `DATA_READY` | `qa_failed` | `DATA_QA_FAILED` |
| `CHART_DRAFT_READY` | `revision_required` | `REVISION_REQUIRED` |
| `AWAITING_PUBLISH_APPROVAL` | `rejected` | `REJECTED` |
| `PUBLISHED` | `correction_needed` | `CORRECTION_PENDING` |
| `PUBLISHED` | `source_updated` | `STALE` |
| `REJECTED` | `restored` | `DISCOVERED` |

## Invariants

1. Every transition writes an `audit_event` row before the `story_cards.status` column is updated.
2. `PUBLISHED` can only be reached after an `approval_decision = APPROVED` row exists in `approvals` for the `chart_spec` entity.
3. `DATA_READY → CHART_DRAFT_READY` requires a `dataset_version.status = QA_PASSED`.
4. Illegal events return an error; the status does not change.

## Implementation

`app/services/state_machine.py` — `transition(current_status, event) → TransitionResult`

The transitions dict is the single source of truth. To add a new transition, add one line to `_TRANSITIONS`.
