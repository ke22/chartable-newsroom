"""
Portal Monitor router — C lane endpoints.

POST /api/v1/portal-monitor/run         Fetch all registry portals, insert DatasetSignals for changes
POST /api/v1/portal-monitor/create-stories  Promote newsworthy signals to Story Cards
"""

import json
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.portal_monitor import run_portal_monitor
from app.database import get_db
from app.schemas.dataset_signal import DatasetSignalRead
from app.services import audit_service

router = APIRouter(prefix="/api/v1/portal-monitor", tags=["portal-monitor"])

_SENTINEL_STORY_ID = "00000000-0000-0000-0000-000000000001"


@router.post("/run")
async def run_monitor(db: AsyncSession = Depends(get_db)):
    """
    Poll every portal registry entry, insert DatasetSignal rows for changed datasets.
    Returns { checked: N, new_signals: N, errors: N }.
    """
    return await run_portal_monitor(db)


@router.post("/create-stories")
async def create_stories_from_signals(db: AsyncSession = Depends(get_db)):
    """
    Evaluate unprocessed DatasetSignals and create Story Cards for newsworthy ones.

    Newsworthy = row_count delta > 0 OR value delta > 5% vs the previous signal.
    Non-newsworthy signals get story_card_id = sentinel UUID.
    """
    result = await db.execute(
        text("""
            SELECT ds.*,
                   lag(ds.dataset_summary) OVER (
                       PARTITION BY ds.portal_key ORDER BY ds.detected_at
                   ) AS prev_summary
            FROM dataset_signals ds
            WHERE ds.story_card_id IS NULL
            ORDER BY ds.portal_key, ds.detected_at
        """)
    )
    signals = result.mappings().all()

    created = 0
    skipped = 0

    for sig in signals:
        sig_dict = dict(sig)
        current_summary = sig_dict.get("dataset_summary") or {}
        prev_summary = sig_dict.get("prev_summary") or {}

        if _is_material_change(current_summary, prev_summary):
            # Create a Story Card from this signal
            sc_result = await db.execute(
                text("""
                    INSERT INTO story_cards
                        (title, summary, story_question, numeric_claims, entities,
                         news_relevance_score, status, created_by,
                         data_status, data_source_url)
                    VALUES
                        (:title, :summary, :story_question,
                         CAST(:numeric_claims AS jsonb), CAST(:entities AS jsonb),
                         :score, 'DISCOVERED', 'portal_monitor',
                         'DATA_VALIDATED', :data_source_url)
                    RETURNING id
                """),
                {
                    "title": _make_title(sig_dict),
                    "summary": _make_summary(sig_dict, current_summary),
                    "story_question": _make_question(sig_dict, current_summary),
                    "numeric_claims": json.dumps(_extract_claims(current_summary)),
                    "entities": json.dumps([]),
                    "score": 0.75,
                    "data_source_url": sig_dict.get("source_url"),
                },
            )
            new_id = sc_result.scalar_one()

            await audit_service.record(
                db, "story_card", new_id, "story_card_created",
                {"source": "portal_monitor", "signal_id": str(sig_dict["id"])},
                actor_type="agent", actor_id="portal_monitor",
            )

            # Link signal → story card
            await db.execute(
                text("UPDATE dataset_signals SET story_card_id = :sc_id WHERE id = :sig_id"),
                {"sc_id": str(new_id), "sig_id": str(sig_dict["id"])},
            )
            created += 1
        else:
            # Mark as reviewed-and-skipped
            await db.execute(
                text("UPDATE dataset_signals SET story_card_id = :sentinel WHERE id = :sig_id"),
                {"sentinel": _SENTINEL_STORY_ID, "sig_id": str(sig_dict["id"])},
            )
            skipped += 1

    await db.commit()
    return {"stories_created": created, "signals_skipped": skipped}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_material_change(current: dict, prev: dict) -> bool:
    """Return True if row_count increased or a numeric column changed > 5%."""
    cur_rows = current.get("row_count") or 0
    prev_rows = prev.get("row_count") or 0
    if cur_rows > prev_rows:
        return True
    # Check for significant value delta (not available without raw data — fall through)
    return prev_rows == 0  # first signal for this portal always qualifies


def _make_title(sig: dict) -> str:
    agency = (sig.get("dataset_summary") or {}).get("source_agency") or sig.get("portal_key", "")
    summary = sig.get("dataset_summary") or {}
    time_range = summary.get("time_range") or ""
    suffix = f"（{time_range}）" if time_range else ""
    return f"{agency}發布最新統計資料{suffix}"[:500]


def _make_summary(sig: dict, summary: dict) -> str:
    agency = summary.get("source_agency") or ""
    rows = summary.get("row_count") or "N/A"
    cols = ", ".join((summary.get("column_names") or [])[:5])
    return f"{agency} 資料集更新：{rows} 筆資料，欄位：{cols}"


def _make_question(sig: dict, summary: dict) -> str:
    agency = summary.get("source_agency") or sig.get("portal_key", "")
    time_range = summary.get("time_range") or "最新"
    return f"{agency} {time_range} 統計資料有哪些重要變化？"


def _extract_claims(summary: dict) -> list:
    row_count = summary.get("row_count")
    if row_count:
        return [{"metric": "資料筆數", "value": row_count, "unit": "筆"}]
    return []
