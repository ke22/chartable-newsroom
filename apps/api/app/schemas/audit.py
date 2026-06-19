from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class AuditEventRead(BaseModel):
    id: UUID
    entity_type: str
    entity_id: UUID
    event_type: str
    actor_type: str
    actor_id: str | None
    payload_json: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
