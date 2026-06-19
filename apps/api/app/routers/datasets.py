import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.schemas.dataset import DataContract, DatasetCreate, DatasetRead, DatasetVersionRead
from app.services import audit_service, qa_service

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])


@router.post("", response_model=DatasetRead, status_code=201)
async def create_dataset(body: DatasetCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("""
            INSERT INTO datasets (name, description, canonical_source_url, license)
            VALUES (:name, :description, :canonical_source_url, :license)
            RETURNING *
        """),
        body.model_dump(),
    )
    row = DatasetRead.model_validate(dict(result.mappings().one()))
    await db.commit()
    return row


@router.post("/import", response_model=DatasetVersionRead, status_code=201)
async def import_dataset(
    file: UploadFile = File(...),
    dataset_name: str = "unnamed",
    contract: str = "{}",
    db: AsyncSession = Depends(get_db),
):
    """Upload a CSV and create a new DatasetVersion. Runs QA immediately."""
    csv_bytes = await file.read()
    checksum = hashlib.sha256(csv_bytes).hexdigest()
    contract_dict = json.loads(contract)
    version_number = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M%S")

    # Save to local storage
    storage_dir = Path(settings.storage_local_path) / "datasets"
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_path = storage_dir / f"{checksum}.csv"
    storage_path.write_bytes(csv_bytes)
    storage_uri = f"local://{storage_path}"

    # Create or find dataset record
    ds_result = await db.execute(
        text("INSERT INTO datasets (name) VALUES (:name) ON CONFLICT DO NOTHING RETURNING id"),
        {"name": dataset_name},
    )
    ds_row = ds_result.mappings().one_or_none()
    if not ds_row:
        ds_result = await db.execute(
            text("SELECT id FROM datasets WHERE name = :name"), {"name": dataset_name}
        )
        ds_row = ds_result.mappings().one()
    dataset_id = ds_row["id"]

    # Run QA
    qa_report = qa_service.run_qa(csv_bytes, contract_dict)

    version_result = await db.execute(
        text("""
            INSERT INTO dataset_versions
                (dataset_id, version_number, source_retrieved_at, checksum,
                 storage_uri, data_contract_json, qa_report_json, status,
                 row_count)
            VALUES
                (:dataset_id, :version_number, NOW(), :checksum,
                 :storage_uri, CAST(:contract AS jsonb), CAST(:qa_report AS jsonb),
                 :status, :row_count)
            RETURNING *
        """),
        {
            "dataset_id": str(dataset_id),
            "version_number": version_number,
            "checksum": checksum,
            "storage_uri": storage_uri,
            "contract": json.dumps(contract_dict),
            "qa_report": json.dumps(qa_report),
            "status": "QA_PASSED" if qa_report["passed"] else "QA_FAILED",
            "row_count": qa_report["row_count"],
        },
    )
    version = DatasetVersionRead.model_validate(dict(version_result.mappings().one()))
    await audit_service.record(db, "dataset_version", version.id,
                               "dataset_imported", {"qa_passed": qa_report["passed"]})
    await db.commit()
    return version


@router.get("/{dataset_id}", response_model=DatasetRead)
async def get_dataset(dataset_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("SELECT * FROM datasets WHERE id = :id"), {"id": str(dataset_id)}
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return DatasetRead.model_validate(dict(row))


@router.get("/{dataset_id}/versions", response_model=list[DatasetVersionRead])
async def list_dataset_versions(dataset_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("SELECT * FROM dataset_versions WHERE dataset_id = :id ORDER BY created_at DESC"),
        {"id": str(dataset_id)},
    )
    return [DatasetVersionRead.model_validate(dict(r)) for r in result.mappings().all()]


@router.post("/{dataset_id}/validate", response_model=dict)
async def validate_dataset(dataset_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("""
            SELECT dv.* FROM dataset_versions dv
            WHERE dv.dataset_id = :id
            ORDER BY dv.created_at DESC LIMIT 1
        """),
        {"id": str(dataset_id)},
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="No dataset versions found")
    return dict(row)["qa_report_json"]
