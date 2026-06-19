from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class EvidencePacketCreate(BaseModel):
    story_card_id: UUID
    primary_source_url: str | None = None
    source_type: str | None = None
    source_credibility_score: float | None = Field(None, ge=0, le=1)
    data_definition: str | None = None
    methodology_note: str | None = None
    time_range: str | None = None
    geographic_scope: str | None = None
    unit: str | None = None
    denominator: str | None = None
    known_limitations: list[str] = []
    reproducibility_status: str | None = None
    rights_status: str | None = None
    verdict: str | None = None   # QUALIFIED | NEEDS_MORE_EVIDENCE | UNSUITABLE_FOR_CHARTING | HIGH_RISK
    risk_flags: list[str] = []


class EvidencePacketRead(EvidencePacketCreate):
    id: UUID
    created_at: datetime

    model_config = {"from_attributes": True}


from pydantic import Field  # noqa: E402 (keep import after class uses it)
