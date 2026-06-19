from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.story_card import (
    ApproveRequest,
    RejectRequest,
    StoryCardCreate,
    StoryCardPatch,
    StoryCardRead,
)
from app.services import audit_service, state_machine

router = APIRouter(prefix="/api/v1/story-cards", tags=["story-cards"])


@router.get("", response_model=list[StoryCardRead])
async def list_story_cards(
    status: str | None = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    query = "SELECT * FROM story_cards"
    params: dict = {"limit": limit}
    if status:
        query += " WHERE status = :status"
        params["status"] = status
    query += " ORDER BY discovered_at DESC LIMIT :limit"
    result = await db.execute(text(query), params)
    rows = result.mappings().all()
    return [StoryCardRead.model_validate(dict(r)) for r in rows]


@router.post("", response_model=StoryCardRead, status_code=201)
async def create_story_card(body: StoryCardCreate, db: AsyncSession = Depends(get_db)):
    import json
    result = await db.execute(
        text("""
            INSERT INTO story_cards (title, summary, event_date, source_document_ids,
                entities, locations, numeric_claims, story_question, created_by)
            VALUES (:title, :summary, :event_date, CAST(:source_doc_ids AS uuid[]),
                CAST(:entities AS jsonb), CAST(:locations AS jsonb), CAST(:numeric_claims AS jsonb),
                :story_question, :created_by)
            RETURNING *
        """),
        {
            "title": body.title,
            "summary": body.summary,
            "event_date": body.event_date,
            "source_doc_ids": "{" + ",".join(str(i) for i in body.source_document_ids) + "}",
            "entities": json.dumps([e for e in body.entities]),
            "locations": json.dumps(body.locations),
            "numeric_claims": json.dumps([c.model_dump() for c in body.numeric_claims]),
            "story_question": body.story_question,
            "created_by": "api",
        },
    )
    row = result.mappings().one()
    card = StoryCardRead.model_validate(dict(row))
    await audit_service.record(db, "story_card", card.id, "story_card_created",
                               {"title": card.title}, actor_type="human", actor_id="api")
    await db.commit()
    return card


@router.get("/{card_id}", response_model=StoryCardRead)
async def get_story_card(card_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("SELECT * FROM story_cards WHERE id = :id"), {"id": str(card_id)}
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Story card not found")
    return StoryCardRead.model_validate(dict(row))


@router.patch("/{card_id}", response_model=StoryCardRead)
async def patch_story_card(card_id: UUID, body: StoryCardPatch, db: AsyncSession = Depends(get_db)):
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")
    set_clause = ", ".join(f"{k} = :{k}" for k in updates)
    updates["id"] = str(card_id)
    updates["updated_at"] = "NOW()"
    result = await db.execute(
        text(f"UPDATE story_cards SET {set_clause}, updated_at = NOW() WHERE id = :id RETURNING *"),
        updates,
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Story card not found")
    card = StoryCardRead.model_validate(dict(row))
    await audit_service.record(db, "story_card", card.id, "story_card_updated", updates)
    await db.commit()
    return card


async def _apply_event(card_id: UUID, event: str, payload: dict, actor: str, db: AsyncSession) -> StoryCardRead:
    result = await db.execute(
        text("SELECT status FROM story_cards WHERE id = :id FOR UPDATE"), {"id": str(card_id)}
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Story card not found")

    tr = state_machine.transition(row["status"], event)
    if not tr.ok:
        raise HTTPException(status_code=409, detail=tr.error)

    result = await db.execute(
        text("UPDATE story_cards SET status = :status, updated_at = NOW() WHERE id = :id RETURNING *"),
        {"status": tr.new_status, "id": str(card_id)},
    )
    updated = StoryCardRead.model_validate(dict(result.mappings().one()))
    await audit_service.record(db, "story_card", card_id, event, payload,
                               actor_type="human", actor_id=actor)
    await db.commit()
    return updated


@router.post("/{card_id}/approve", response_model=StoryCardRead)
async def approve_story_card(card_id: UUID, body: ApproveRequest, db: AsyncSession = Depends(get_db)):
    return await _apply_event(card_id, "editorial_approved",
                              {"comment": body.comment}, body.reviewer_id, db)


@router.post("/{card_id}/reject", response_model=StoryCardRead)
async def reject_story_card(card_id: UUID, body: RejectRequest, db: AsyncSession = Depends(get_db)):
    return await _apply_event(card_id, "rejected",
                              {"reason": body.reason}, body.reviewer_id, db)


@router.post("/{card_id}/shortlist", response_model=StoryCardRead)
async def shortlist_story_card(card_id: UUID, db: AsyncSession = Depends(get_db)):
    return await _apply_event(card_id, "shortlisted", {}, "system", db)


@router.post("/{card_id}/qualify", response_model=StoryCardRead)
async def qualify_story_card(card_id: UUID, db: AsyncSession = Depends(get_db)):
    return await _apply_event(card_id, "qualified", {}, "system", db)


@router.post("/{card_id}/send-for-review", response_model=StoryCardRead)
async def send_for_review(card_id: UUID, db: AsyncSession = Depends(get_db)):
    return await _apply_event(card_id, "sent_for_review", {}, "system", db)
