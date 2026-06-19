"""
Intake router — trigger RSS ingestion and shortlist top candidates.
"""

import json

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.intake_agent import run_intake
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
                     news_relevance_score, status, created_by)
                VALUES
                    (:title, :summary, :story_question, CAST(:numeric_claims AS jsonb),
                     CAST(:entities AS jsonb), :score, 'DISCOVERED', 'intake_agent')
                RETURNING *
            """),
            {
                "title": c.get("title", "")[:500],
                "summary": c.get("description", ""),
                "story_question": c.get("story_question"),
                "numeric_claims": json.dumps(c.get("numeric_claims", [])),
                "entities": json.dumps(c.get("entities", [])),
                "score": c.get("news_relevance_score"),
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
async def shortlist_top_candidates(db: AsyncSession = Depends(get_db)):
    """Advance the top-5 DISCOVERED cards (by relevance score) to SHORTLISTED."""
    result = await db.execute(
        text("""
            SELECT * FROM story_cards
            WHERE status = 'DISCOVERED'
            ORDER BY news_relevance_score DESC NULLS LAST
            LIMIT 5
        """)
    )
    rows = result.mappings().all()

    shortlisted: list[StoryCardRead] = []
    for row in rows:
        card_id = row["id"]
        current_status = row["status"]

        # Walk the state machine: DISCOVERED → ENRICHED → QUALIFICATION_PENDING → QUALIFIED → SHORTLISTED
        steps = [
            ("enrich_complete",          "ENRICHED"),
            ("qualification_started",    "QUALIFICATION_PENDING"),
            ("qualified",                "QUALIFIED"),
            ("shortlisted",              "SHORTLISTED"),
        ]
        for event, expected_new_status in steps:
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
        updated_row = updated.mappings().one()
        shortlisted.append(StoryCardRead.model_validate(dict(updated_row)))

    await db.commit()
    return shortlisted
