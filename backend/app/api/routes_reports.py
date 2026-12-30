from __future__ import annotations

from fastapi import APIRouter

from app.schemas.lab import ReportResponse
from app.services.report_service import generate_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/generate", response_model=ReportResponse)
def generate():
    return generate_report()
