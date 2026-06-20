"""
Intake router — trigger RSS ingestion and shortlist top candidates.
"""

import asyncio
import json

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.data_validation_agent import (
    DATA_PARTIAL,
    DATA_SEARCHING,
    DATA_UNUSABLE,
    DATA_VALIDATED,
    validate_story_data,
)
from app.agents.intake_agent import run_intake
from app.agents.shortlist_auditor import audit_shortlist
from app.database import get_db
from app.schemas.story_card import StoryCardRead
from app.services import audit_service, state_machine

router = APIRouter(prefix="/api/v1/intake", tags=["intake"])


@router.post("/run")
async def run_intake_endpoint(limit: int = 20, db: AsyncSession = Depends(get_db)):
    """Fetch CNA RSS, extract chartable claims, insert as DISCOVERED story cards."""
    candidates = await run_intake(limit=limit)
    created = 0
    skipped = 0
    titles: list[str] = []

    for c in candidates:
        if not c.get("has_chartable_claim"):
            skipped += 1
            continue
        result = await db.execute(
            text("""
                INSERT INTO story_cards
                    (title, summary, story_question, numeric_claims, entities,
                     news_relevance_score, status, created_by, story_dimensions)
                VALUES
                    (:title, :summary, :story_question, CAST(:numeric_claims AS jsonb),
                     CAST(:entities AS jsonb), :score, 'DISCOVERED', 'intake_agent',
                     CAST(:story_dimensions AS jsonb))
                RETURNING *
            """),
            {
                "title": c.get("title", "")[:500],
                "summary": c.get("description", ""),
                "story_question": c.get("story_question"),
                "numeric_claims": json.dumps(c.get("numeric_claims", [])),
                "entities": json.dumps(c.get("entities", [])),
                "score": c.get("news_relevance_score"),
                "story_dimensions": json.dumps(
                    c.get("story_dimensions") or {"metric": [], "scope": [], "geo": [], "time_period": ""}
                ),
            },
        )
        row = result.mappings().one()
        await audit_service.record(
            db, "story_card", row["id"], "story_card_created",
            {"title": row["title"], "source": "intake_agent"},
            actor_type="agent", actor_id="intake_agent",
        )
        created += 1
        titles.append(c.get("title", ""))

    await db.commit()
    return {"created": created, "skipped": skipped, "candidates": titles}


@router.post("/shortlist", response_model=list[StoryCardRead])
async def shortlist_top_candidates(limit: int = 5, db: AsyncSession = Depends(get_db)):
    """
    B-gate → adversarial audit → shortlist.

    1. Fetch 3× pool of DISCOVERED candidates
    2. Run data validation (B) on each in parallel — only DATA_VALIDATED or DATA_PARTIAL pass
    3. Write data_status back to each story card row
    4. Run adversarial auditor on passing cards (receives dataset_summary)
    5. Promote up to `limit` stories to SHORTLISTED
    """
    result = await db.execute(
        text("""
            SELECT * FROM story_cards
            WHERE status = 'DISCOVERED'
            ORDER BY news_relevance_score DESC NULLS LAST
            LIMIT :pool
        """),
        {"pool": limit * 3},
    )
    rows = result.mappings().all()
    if not rows:
        return []

    cards = [dict(r) for r in rows]

    # ── Step 1: Run data validation in parallel ───────────────────────────────
    validation_results = await asyncio.gather(
        *[validate_story_data(c) for c in cards]
    )

    # Write data_status back and filter — DATA_SEARCHING / DATA_UNUSABLE blocked
    validated_cards: list[dict] = []
    for card, vr in zip(cards, validation_results):
        await db.execute(
            text("""
                UPDATE story_cards
                SET data_status = :ds, data_source_url = :url, updated_at = NOW()
                WHERE id = CAST(:id AS uuid)
            """),
            {
                "ds": vr.data_status,
                "url": vr.data_source_url,
                "id": str(card["id"]),
            },
        )
        if vr.data_status in (DATA_VALIDATED, DATA_PARTIAL):
            card["_dataset_summary"] = vr.dataset_summary
            validated_cards.append(card)
        else:
            await audit_service.record(
                db, "story_card", card["id"], "data_validation_failed",
                {"data_status": vr.data_status, "title": card.get("title", "")},
                actor_type="agent", actor_id="data_validation_agent",
            )

    if not validated_cards:
        await db.commit()
        return []

    # ── Step 2: Adversarial audit (receives dataset_summary) ─────────────────
    verdicts = await audit_shortlist(validated_cards)
    passing_ids = {v["id"] for v in verdicts if v.get("verdict") == "keep"}

    # ── Step 3: Promote passing stories ──────────────────────────────────────
    shortlisted: list[StoryCardRead] = []
    for row in rows:
        if len(shortlisted) >= limit:
            break
        card_id = row["id"]
        if str(card_id) not in passing_ids:
            v = next((v for v in verdicts if v["id"] == str(card_id)), {})
            if v:
                await audit_service.record(
                    db, "story_card", card_id, "audit_rejected",
                    {"reason": _verdict_summary(v)},
                    actor_type="agent", actor_id="shortlist_auditor",
                )
            continue

        current_status = row["status"]
        steps = [
            ("enrich_complete",       "ENRICHED"),
            ("qualification_started", "QUALIFICATION_PENDING"),
            ("qualified",             "QUALIFIED"),
            ("shortlisted",           "SHORTLISTED"),
        ]
        for event, _ in steps:
            tr = state_machine.transition(current_status, event)
            if not tr.ok:
                break
            await db.execute(
                text("UPDATE story_cards SET status = :status, updated_at = NOW() WHERE id = :id"),
                {"status": tr.new_status, "id": str(card_id)},
            )
            await audit_service.record(
                db, "story_card", card_id, event, {},
                actor_type="agent", actor_id="intake_agent",
            )
            current_status = tr.new_status

        updated = await db.execute(
            text("SELECT * FROM story_cards WHERE id = :id"), {"id": str(card_id)}
        )
        shortlisted.append(StoryCardRead.model_validate(dict(updated.mappings().one())))

    await db.commit()
    return shortlisted


@router.post("/audit-shortlist")
async def audit_shortlist_endpoint(db: AsyncSession = Depends(get_db)):
    """
    Adversarial quality audit of all SHORTLISTED stories.

    Each story is checked by an independent skeptical agent on three dimensions:
      chartability / taiwan_mechanism / editorial_value
    Stories failing ≥2 checks are demoted back to DISCOVERED.
    """
    result = await db.execute(
        text("SELECT * FROM story_cards WHERE status = 'SHORTLISTED' ORDER BY news_relevance_score DESC NULLS LAST")
    )
    rows = result.mappings().all()
    cards = [dict(r) for r in rows]

    if not cards:
        return {"kept": 0, "demoted": 0, "verdicts": []}

    verdicts = await audit_shortlist(cards)

    kept = 0
    demoted = 0
    for v in verdicts:
        if v.get("verdict") == "reject":
            # Demote: walk state machine back isn't supported, so force-set to DISCOVERED
            await db.execute(
                text("UPDATE story_cards SET status = 'DISCOVERED', updated_at = NOW() WHERE id = CAST(:id AS uuid)"),
                {"id": v["id"]},
            )
            await audit_service.record(
                db, "story_card", v["id"], "audit_rejected",
                {
                    "reason": _verdict_summary(v),
                    "chartability": v.get("chartability", {}).get("verdict"),
                    "taiwan_mechanism": v.get("taiwan_mechanism", {}).get("verdict"),
                    "editorial_value": v.get("editorial_value", {}).get("verdict"),
                },
                actor_type="agent", actor_id="shortlist_auditor",
            )
            demoted += 1
        else:
            kept += 1

    await db.commit()
    return {"kept": kept, "demoted": demoted, "verdicts": verdicts}


def _verdict_summary(v: dict) -> str:
    fails = [
        dim for dim in ("chartability", "taiwan_mechanism", "editorial_value")
        if v.get(dim, {}).get("verdict") == "fail"
    ]
    reasons = [v.get(dim, {}).get("reason", "") for dim in fails]
    return " | ".join(r for r in reasons if r)
