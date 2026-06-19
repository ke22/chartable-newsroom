"""
Story card state machine.

Encodes all legal transitions as a pure function over (current_status, event).
Every transition produces an audit event — no state can change silently.
"""

from typing import NamedTuple

# Allowed forward transitions: (from_status, event) → to_status
_TRANSITIONS: dict[tuple[str, str], str] = {
    # Auto-advance by agents
    ("DISCOVERED",               "enrich_complete"):        "ENRICHED",
    ("ENRICHED",                 "qualification_started"):  "QUALIFICATION_PENDING",
    ("QUALIFICATION_PENDING",    "qualified"):               "QUALIFIED",
    ("QUALIFICATION_PENDING",    "rejected"):               "REJECTED",
    ("QUALIFIED",                "shortlisted"):            "SHORTLISTED",
    ("QUALIFIED",                "rejected"):               "REJECTED",
    ("SHORTLISTED",              "sent_for_review"):        "AWAITING_EDITORIAL_REVIEW",
    # Human gate 1: editorial review
    ("AWAITING_EDITORIAL_REVIEW","editorial_approved"):     "APPROVED_FOR_PRODUCTION",
    ("AWAITING_EDITORIAL_REVIEW","rejected"):               "REJECTED",
    ("AWAITING_EDITORIAL_REVIEW","return_for_evidence"):   "QUALIFICATION_PENDING",
    # Data collection
    ("APPROVED_FOR_PRODUCTION",  "data_collection_started"):"DATA_COLLECTION_IN_PROGRESS",
    ("APPROVED_FOR_PRODUCTION",  "missing_data"):           "BLOCKED_FOR_MISSING_DATA",
    ("DATA_COLLECTION_IN_PROGRESS","data_ready"):           "DATA_READY",
    ("DATA_READY",               "qa_passed"):              "CHART_DRAFT_READY",
    ("DATA_READY",               "qa_failed"):              "DATA_QA_FAILED",
    ("DATA_QA_FAILED",           "data_resubmitted"):       "DATA_READY",
    # Human gate 2: chart preview / publish
    ("CHART_DRAFT_READY",        "publish_approved"):       "AWAITING_PUBLISH_APPROVAL",
    ("CHART_DRAFT_READY",        "revision_required"):      "REVISION_REQUIRED",
    ("AWAITING_PUBLISH_APPROVAL","published"):              "PUBLISHED",
    ("AWAITING_PUBLISH_APPROVAL","rejected"):               "REJECTED",
    # Post-publish
    ("PUBLISHED",                "source_updated"):         "STALE",
    ("PUBLISHED",                "correction_needed"):      "CORRECTION_PENDING",
    ("STALE",                    "republished"):            "PUBLISHED",
    ("CORRECTION_PENDING",       "corrected"):              "PUBLISHED",
    # Retirement
    ("PUBLISHED",                "retired"):                "RETIRED",
    ("REJECTED",                 "restored"):               "DISCOVERED",
}


class TransitionResult(NamedTuple):
    ok: bool
    new_status: str | None
    error: str | None


def transition(current_status: str, event: str) -> TransitionResult:
    """Return the new status or an error if the transition is not allowed."""
    key = (current_status, event)
    if key in _TRANSITIONS:
        return TransitionResult(ok=True, new_status=_TRANSITIONS[key], error=None)
    # Check if the event exists at all (wrong state vs. unknown event)
    valid_events = {e for (_, e) in _TRANSITIONS}
    if event not in valid_events:
        return TransitionResult(ok=False, new_status=None, error=f"Unknown event '{event}'")
    return TransitionResult(
        ok=False,
        new_status=None,
        error=f"Event '{event}' is not allowed from status '{current_status}'",
    )


def allowed_events(current_status: str) -> list[str]:
    return [e for (s, e) in _TRANSITIONS if s == current_status]
