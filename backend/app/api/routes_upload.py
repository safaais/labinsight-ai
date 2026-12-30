"""
Unified upload endpoint. Handles CSV, Excel, PDF, and URL sources through
the ingestion dispatcher. Returns a normal response describing what was
accepted, what was rejected, and any warnings.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.schemas.lab import LabResultRecord, UploadResponse
from app.services import data_service, repository
from app.services.ingestion.base import IngestionError
from app.services.ingestion.dispatcher import ingest_file, ingest_from_url

router = APIRouter(tags=["upload"])

MAX_FILE_BYTES = 20 * 1024 * 1024  # 20 MB


def _persist(ingestion, patient_id: str) -> UploadResponse:
    """Convert ingested rows into LabResultRecords and store them."""
    records: list[LabResultRecord] = []
    for row in ingestion.rows:
        standardized = data_service.standardize_test_name(row.test_name)
        status = data_service.classify_status(row.value, row.reference_low, row.reference_high)
        ts = datetime.fromisoformat(row.timestamp) if row.timestamp else datetime.now()
        records.append(LabResultRecord(
            id=str(uuid.uuid4()),
            patient_id=row.patient_id or patient_id,
            timestamp=ts,
            test_name=row.test_name,
            standardized_test_name=standardized,
            value=row.value,
            unit=row.unit,
            reference_low=row.reference_low,
            reference_high=row.reference_high,
            status=status,
            specimen_type="blood",
            source=row.source,
            is_synthetic=False,
        ))

    if not records:
        raise HTTPException(400, "No valid lab rows found in the input.")

    repository.add_records(records)

    return UploadResponse(
        accepted=len(records),
        rejected=0,
        unrecognized_columns=ingestion.unrecognized_columns,
        warnings=ingestion.warnings + [f"Source type: {ingestion.source_type}"],
        results=records,
    )


@router.post("/upload", response_model=UploadResponse)
async def upload(
    file: UploadFile = File(...),
    patient_id: str = Form("ME"),
    report_date: Optional[str] = Form(None),
):
    content = await file.read()
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, f"File exceeds {MAX_FILE_BYTES // (1024*1024)} MB limit.")

    try:
        ingestion = ingest_file(
            content,
            filename=file.filename or "upload",
            patient_id=patient_id,
            report_date=report_date,
        )
    except IngestionError as e:
        raise HTTPException(400, str(e))

    return _persist(ingestion, patient_id)


class UrlRequest(BaseModel):
    url: str
    patient_id: str = "ME"


@router.post("/upload/from-url", response_model=UploadResponse)
async def upload_from_url(req: UrlRequest):
    try:
        ingestion = ingest_from_url(req.url, patient_id=req.patient_id)
    except IngestionError as e:
        raise HTTPException(400, str(e))

    return _persist(ingestion, req.patient_id)