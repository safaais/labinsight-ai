"""
Dispatcher: figure out which ingestor to use, run it, and return a
normalized IngestionResult. This is the single entry point used by the API.
"""
from __future__ import annotations

from typing import Optional

from app.services.ingestion.base import IngestionError, IngestionResult
from app.services.ingestion.csv_ingestor import ingest_csv
from app.services.ingestion.excel_ingestor import ingest_excel
from app.services.ingestion.pdf_ingestor import ingest_pdf
from app.services.ingestion.url_ingestor import ingest_url


def ingest_file(
    file_bytes: bytes,
    filename: str,
    patient_id: str = "ME",
    report_date: Optional[str] = None,
) -> IngestionResult:
    lower = filename.lower()
    if lower.endswith(".csv"):
        return ingest_csv(file_bytes, source="upload")
    if lower.endswith((".xlsx", ".xls")):
        return ingest_excel(file_bytes, filename=filename, source="upload")
    if lower.endswith(".pdf"):
        return ingest_pdf(file_bytes, patient_id=patient_id, report_date=report_date)
    raise IngestionError(
        f"Unsupported file type: {filename}. "
        "Supported: .csv, .xlsx, .xls, .pdf — or provide a URL."
    )


def ingest_from_url(url: str, patient_id: str = "ME") -> IngestionResult:
    return ingest_url(url, patient_id=patient_id)