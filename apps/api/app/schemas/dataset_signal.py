from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class DatasetSignalRead(BaseModel):
    id: UUID
    portal_key: str
    dataset_title: str | None
    source_url: str
    detected_at: datetime
    dataset_summary: dict[str, Any] | None
    story_card_id: UUID | None

    model_config = {"from_attributes": True}


class DatasetSignalCreate(BaseModel):
    portal_key: str
    dataset_title: str | None = None
    source_url: str
    dataset_summary: dict[str, Any] | None = None
    story_card_id: UUID | None = None
