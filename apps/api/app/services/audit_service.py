"""
Immutable audit trail.

Every state transition, approval, and agent decision writes an audit event.
Audit events are append-only — never updated or deleted.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def record(
    db: AsyncSession,
    entity_type: str,
    entity_id: UUID,
    event_type: str,
    payload: dict[str, Any] | None = None,
    actor_type: str = "system",
    actor_id: str | None = None,
) -> None:
    await db.execute(
        text("""
            INSERT INTO audit_events (entity_type, entity_id, event_type, actor_type, actor_id, payload_json)
            VALUES (:entity_type, :entity_id, :event_type, :actor_type, :actor_id, CAST(:payload AS jsonb))
        """),
        {
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "event_type": event_type,
            "actor_type": actor_type,
            "actor_id": actor_id,
            "payload": __import__("json").dumps(payload or {}),
        },
    )
