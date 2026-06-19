from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class DataContractMeasure(BaseModel):
    name: str
    unit: str
    aggregation: str  # sum | mean | derived | count


class DataContract(BaseModel):
    dataset_name: str
    version: str
    source_url: str
    time_field: str | None = None
    geography_field: str | None = None
    dimensions: list[str] = []
    measures: list[DataContractMeasure] = []
    required_fields: list[str] = []
    known_limitations: list[str] = []


class DatasetCreate(BaseModel):
    name: str
    description: str | None = None
    canonical_source_url: str | None = None
    license: str | None = None


class DatasetRead(DatasetCreate):
    id: UUID
    owner: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetVersionRead(BaseModel):
    id: UUID
    dataset_id: UUID
    version_number: str
    source_retrieved_at: datetime | None
    schema_json: dict[str, Any]
    row_count: int | None
    checksum: str | None
    storage_uri: str | None
    data_contract_json: dict[str, Any]
    qa_report_json: dict[str, Any]
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class QAReport(BaseModel):
    passed: bool
    checks: list[dict[str, Any]]
    errors: list[str]
    warnings: list[str]
    row_count: int
    null_counts: dict[str, int]
