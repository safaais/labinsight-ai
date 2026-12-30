from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.lab import LabResultRecord, TestHistory, UploadResponse
from app.services import analytics_service, data_service, repository
from app.services.synthetic_data import dataset_to_long_records, generate_bmp_dataset

router = APIRouter(tags=["lab-results"])


# ⚠️ تم حذف POST /upload من هنا - انتقل إلى routes_upload.py


@router.post("/upload/synthetic-demo", response_model=UploadResponse)
async def load_synthetic_demo():
    """Loads the clearly-labeled synthetic demo dataset - see /data/README.md."""
    df = generate_bmp_dataset()
    raw_records = dataset_to_long_records(df)

    records = []
    for r in raw_records:
        status = data_service.classify_status(r["value"], r["reference_low"], r["reference_high"])
        records.append(LabResultRecord(status=status, **r))

    repository.add_records(records)
    return UploadResponse(accepted=len(records), rejected=0, results=records)


@router.get("/lab-results", response_model=list[LabResultRecord])
def list_lab_results():
    return repository.all_records()


@router.get("/lab-results/{result_id}", response_model=LabResultRecord)
def get_lab_result(result_id: str):
    record = repository.get_by_id(result_id)
    if not record:
        raise HTTPException(status_code=404, detail="Result not found")
    return record


@router.get("/lab-results/{result_id}/trends", response_model=TestHistory)
def get_result_trend(result_id: str):
    record = repository.get_by_id(result_id)
    if not record:
        raise HTTPException(status_code=404, detail="Result not found")
    history = repository.get_by_test_name(record.standardized_test_name)
    return TestHistory(test_name=record.standardized_test_name, unit=record.unit, points=history)


@router.delete("/lab-results")
def clear_lab_results():
    repository.clear()
    return {"cleared": True}


@router.get("/dashboard/summary")
def dashboard_summary():
    records = repository.all_records()
    counts = analytics_service.category_counts(records)
    test_names = repository.distinct_test_names()
    return {
        "total_tests": len(records),
        "counts": counts,
        "distinct_tests": test_names,
        "has_synthetic_data": any(r.is_synthetic for r in records),
    }