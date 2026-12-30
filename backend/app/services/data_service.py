"""
Deterministic data ingestion and normalization.

No LLM involvement here by design (see docs/architecture.md, Section 19 of
the original spec: "do not use an LLM for deterministic validation"). Column
name matching uses a synonym table; anything unmatched is flagged for the
user rather than silently dropped or guessed by a model.
"""
from __future__ import annotations

import io
import uuid
from datetime import datetime, timezone
from typing import Optional

import pandas as pd

from app.schemas.lab import LabResultRecord, ResultStatus, SpecimenType, UploadResponse

# Canonical test name -> accepted raw synonyms (case-insensitive, whitespace-trimmed)
COLUMN_SYNONYMS: dict[str, list[str]] = {
    "Hemoglobin": ["hb", "hgb", "haemoglobin", "hemoglobin"],
    "Hematocrit": ["hct", "haematocrit", "hematocrit"],
    "RBC": ["rbc", "red blood cell count", "red blood cells"],
    "WBC": ["wbc", "white blood cell count", "white blood cells"],
    "MCV": ["mcv", "mean corpuscular volume"],
    "MCH": ["mch", "mean corpuscular hemoglobin"],
    "MCHC": ["mchc", "mean corpuscular hemoglobin concentration"],
    "RDW": ["rdw", "red cell distribution width"],
    "Platelets": ["plt", "platelets", "platelet count"],
    "Sodium": ["na", "sodium", "na+"],
    "Potassium": ["k", "potassium", "k+"],
    "Chloride": ["cl", "chloride", "cl-"],
    "CO2": ["co2", "bicarbonate", "hco3"],
    "BUN": ["bun", "blood urea nitrogen", "urea nitrogen"],
    "Creatinine": ["cr", "creat", "creatinine"],
    "Glucose": ["glu", "glucose", "blood glucose", "fasting glucose"],
}

REQUIRED_COLUMNS = ["patient_id", "test_name", "value"]


def _build_reverse_lookup() -> dict[str, str]:
    lookup = {}
    for canonical, synonyms in COLUMN_SYNONYMS.items():
        for s in synonyms:
            lookup[s.lower().strip()] = canonical
        lookup[canonical.lower()] = canonical
    return lookup


_REVERSE_LOOKUP = _build_reverse_lookup()


def standardize_test_name(raw_name: str) -> str:
    key = raw_name.lower().strip()
    return _REVERSE_LOOKUP.get(key, raw_name.strip())


def classify_status(
    value: float, low: Optional[float], high: Optional[float]
) -> ResultStatus:
    if low is None or high is None:
        return ResultStatus.UNKNOWN
    if value < low:
        return ResultStatus.LOW
    if value > high:
        return ResultStatus.HIGH
    return ResultStatus.NORMAL


def parse_csv_upload(file_bytes: bytes, source: str = "upload") -> UploadResponse:
    """Parse an uploaded CSV into standardized LabResultRecords.

    Never silently invents a reference range: if the file doesn't supply
    reference_low/reference_high for a row, status is UNKNOWN rather than
    guessed.
    """
    df = pd.read_csv(io.BytesIO(file_bytes))
    df.columns = [c.strip().lower() for c in df.columns]

    unrecognized_columns = [
        c for c in df.columns if c not in REQUIRED_COLUMNS
        and c not in {"timestamp", "unit", "reference_low", "reference_high", "specimen_type"}
    ]

    missing_required = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    warnings: list[str] = []
    if missing_required:
        warnings.append(
            f"Missing required column(s): {', '.join(missing_required)}. "
            "No rows could be processed."
        )
        return UploadResponse(
            accepted=0,
            rejected=len(df),
            unrecognized_columns=unrecognized_columns,
            warnings=warnings,
            results=[],
        )

    results: list[LabResultRecord] = []
    rejected = 0

    for _, row in df.iterrows():
        try:
            raw_test_name = str(row["test_name"])
            standardized = standardize_test_name(raw_test_name)
            value = float(row["value"])
            low = (
                float(row["reference_low"])
                if "reference_low" in df.columns and pd.notna(row.get("reference_low"))
                else None
            )
            high = (
                float(row["reference_high"])
                if "reference_high" in df.columns and pd.notna(row.get("reference_high"))
                else None
            )
            timestamp = (
                pd.to_datetime(row["timestamp"]).to_pydatetime()
                if "timestamp" in df.columns and pd.notna(row.get("timestamp"))
                else datetime.now(timezone.utc)
            )
            unit = (
                str(row["unit"])
                if "unit" in df.columns and pd.notna(row.get("unit"))
                else ""
            )
            specimen_raw = (
                str(row.get("specimen_type", "blood")).lower()
                if "specimen_type" in df.columns
                else "blood"
            )
            specimen_type = (
                specimen_raw
                if specimen_raw in {s.value for s in SpecimenType}
                else SpecimenType.OTHER
            )

            results.append(
                LabResultRecord(
                    id=str(uuid.uuid4()),
                    patient_id=str(row["patient_id"]),
                    timestamp=timestamp,
                    test_name=raw_test_name,
                    standardized_test_name=standardized,
                    value=value,
                    unit=unit,
                    reference_low=low,
                    reference_high=high,
                    status=classify_status(value, low, high),
                    specimen_type=specimen_type,
                    source=source,
                    is_synthetic=False,
                )
            )
        except (ValueError, KeyError, TypeError):
            rejected += 1
            continue

    if not results and rejected:
        warnings.append("All rows failed validation; no results were accepted.")

    return UploadResponse(
        accepted=len(results),
        rejected=rejected,
        unrecognized_columns=unrecognized_columns,
        warnings=warnings,
        results=results,
    )