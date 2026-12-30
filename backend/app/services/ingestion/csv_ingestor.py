"""
CSV ingestion. Refactored out of data_service.py to make room for other
ingestors. Behavior is identical to before - deterministic parsing, explicit
warnings for missing columns, no invented reference ranges.
"""
from __future__ import annotations

import io
import re
from datetime import datetime, timezone

import pandas as pd

from app.services.ingestion.base import IngestionError, IngestionResult, IngestedRow

REQUIRED_COLUMNS = ["patient_id", "test_name", "value"]
OPTIONAL_COLUMNS = {"timestamp", "unit", "reference_low", "reference_high", "specimen_type"}


def _to_float(v) -> float | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if s == "" or s.lower() in {"na", "n/a", "null", "-", "—"}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def ingest_csv(file_bytes: bytes, source: str = "upload") -> IngestionResult:
    df = pd.read_csv(io.BytesIO(file_bytes))
    df.columns = [c.strip().lower() for c in df.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise IngestionError(
            f"Missing required column(s): {', '.join(missing)}. "
            f"Expected: {', '.join(REQUIRED_COLUMNS)}"
        )

    unrecognized = [
        c for c in df.columns
        if c not in REQUIRED_COLUMNS and c not in OPTIONAL_COLUMNS
    ]

    rows: list[IngestedRow] = []
    warnings: list[str] = []
    rejected = 0

    for _, r in df.iterrows():
        try:
            value = _to_float(r["value"])
            if value is None:
                rejected += 1
                continue

            low = _to_float(r.get("reference_low")) if "reference_low" in df.columns else None
            high = _to_float(r.get("reference_high")) if "reference_high" in df.columns else None

            ts = None
            if "timestamp" in df.columns and pd.notna(r.get("timestamp")):
                try:
                    ts = pd.to_datetime(r["timestamp"]).to_pydatetime().isoformat()
                except Exception:
                    ts = None

            unit = str(r["unit"]) if "unit" in df.columns and pd.notna(r.get("unit")) else ""

            rows.append(IngestedRow(
                patient_id=str(r["patient_id"]),
                timestamp=ts,
                test_name=str(r["test_name"]),
                value=value,
                unit=unit,
                reference_low=low,
                reference_high=high,
                source=source,
            ))
        except (ValueError, TypeError, KeyError):
            rejected += 1

    if rejected:
        warnings.append(f"{rejected} row(s) skipped due to invalid values.")

    return IngestionResult(
        rows=rows,
        warnings=warnings,
        unrecognized_columns=unrecognized,
        source_type="csv",
    )