from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.audit import AuditEventRead

router = APIRouter(prefix="/api/v1", tags=["audit"])


@router.get("/audit-events", response_model=list[AuditEventRead])
async def list_audit_events(
    entity_type: str | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    query = "SELECT * FROM audit_events"
    params: dict = {"limit": limit}
    if entity_type:
        query += " WHERE entity_type = :entity_type"
        params["entity_type"] = entity_type
    query += " ORDER BY created_at DESC LIMIT :limit"
    result = await db.execute(text(query), params)
    return [AuditEventRead.model_validate(dict(r)) for r in result.mappings().all()]


@router.get("/entities/{entity_type}/{entity_id}/provenance", response_model=list[AuditEventRead])
async def get_provenance(entity_type: str, entity_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("""
            SELECT * FROM audit_events
            WHERE entity_type = :entity_type AND entity_id = :entity_id
            ORDER BY created_at ASC
        """),
        {"entity_type": entity_type, "entity_id": str(entity_id)},
    )
    return [AuditEventRead.model_validate(dict(r)) for r in result.mappings().all()]
