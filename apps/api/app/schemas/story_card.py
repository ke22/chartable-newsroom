from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class NumericClaim(BaseModel):
    value: float | str
    unit: str | None = None
    context: str


class StoryCardCreate(BaseModel):
    title: str
    summary: str | None = None
    event_date: date | None = None
    source_document_ids: list[UUID] = []
    entities: list[dict[str, Any]] = []
    locations: list[dict[str, Any]] = []
    numeric_claims: list[NumericClaim] = []
    story_question: str | None = None


class StoryCardRead(BaseModel):
    id: UUID
    title: str
    summary: str | None
    event_date: date | None
    discovered_at: datetime
    source_document_ids: list[UUID]
    entities: list[dict[str, Any]]
    locations: list[dict[str, Any]]
    numeric_claims: list[dict[str, Any]]
    story_question: str | None
    news_relevance_score: float | None
    trend_signal_score: float | None
    status: str
    created_by: str
    updated_at: datetime
    data_status: str | None = None
    data_source_url: str | None = None
    story_dimensions: dict | None = None

    model_config = {"from_attributes": True}


class StoryCardPatch(BaseModel):
    title: str | None = None
    summary: str | None = None
    story_question: str | None = None
    event_date: date | None = None


class ApproveRequest(BaseModel):
    comment: str | None = None
    reviewer_id: str = "anonymous"


class RejectRequest(BaseModel):
    reason: str
    reviewer_id: str = "anonymous"
