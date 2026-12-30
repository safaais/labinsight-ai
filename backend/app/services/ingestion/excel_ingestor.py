"""
Excel ingestion. Reads the first sheet, delegates to the same parsing rules
as CSV. Supports .xlsx (via openpyxl) and legacy .xls (via xlrd).
"""
from __future__ import annotations

import io

import pandas as pd

from app.services.ingestion.base import IngestionError, IngestionResult
from app.services.ingestion.csv_ingestor import ingest_csv


def ingest_excel(file_bytes: bytes, filename: str, source: str = "upload") -> IngestionResult:
    try:
        xls = pd.ExcelFile(io.BytesIO(file_bytes))
    except Exception as e:
        raise IngestionError(f"Could not read Excel file: {e}")

    if not xls.sheet_names:
        raise IngestionError("Excel file has no sheets.")

    # Use the first sheet. A future enhancement could let the user pick.
    df = xls.parse(xls.sheet_names[0])

    # Re-serialize as CSV bytes and reuse the CSV ingestor - keeps
    # normalization rules in exactly one place.
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    result = ingest_csv(csv_bytes, source=source)
    result.source_type = "excel"
    return result