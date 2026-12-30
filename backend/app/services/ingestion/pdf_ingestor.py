"""
PDF ingestion for laboratory reports.

Strategy:
1. Try pdfplumber's table extraction (works for tabular PDFs).
2. Fall back to line-based text parsing (works for report-style PDFs).
3. Both paths go through the same row-to-record mapper.

This module does NOT use an LLM for numeric extraction - the spec requires
deterministic parsing for numbers. Any LLM-assisted enrichment (for tricky
layouts) would happen as a separate, clearly-flagged step.

Known limitation: scanned/image-only PDFs are not supported without OCR.
The API returns a clear error in that case.
"""
from __future__ import annotations

import io
import re
from typing import Optional

import pdfplumber

from app.services.ingestion.base import (
    IngestionError,
    IngestionResult,
    IngestedRow,
)

# ---------------------------------------------------------------------------
# Test name synonyms
# ---------------------------------------------------------------------------

TEST_NAME_ALIASES = {
    # CBC
    "hb": "Hemoglobin", "hgb": "Hemoglobin", "hemoglobin": "Hemoglobin",
    "haemoglobin": "Hemoglobin",
    "hct": "Hematocrit", "hematocrit": "Hematocrit",
    "rbc": "RBC", "wbc": "WBC",
    "plt": "Platelets", "platelets": "Platelets",
    "mcv": "MCV", "mch": "MCH", "mchc": "MCHC", "rdw": "RDW",

    # Differential counts (common in reports as "<X> count")
    "basophils": "Basophils",
    "eosinophils": "Eosinophils",
    "lymphocytes": "Lymphocytes",
    "monocytes": "Monocytes",
    "neutrophils": "Neutrophils",

    # Metabolic
    "glucose": "Glucose", "glu": "Glucose",
    "fasting blood sugar": "Fasting Blood Sugar",
    "fasting glucose": "Fasting Blood Sugar",
    "fbs": "Fasting Blood Sugar",
    "creatinine": "Creatinine", "creat": "Creatinine",
    "bun": "BUN", "urea": "BUN",
    "sodium": "Sodium", "potassium": "Potassium",
    "chloride": "Chloride", "calcium": "Calcium",

    # Proteins
    "albumin": "Albumin",
    "globulin": "Globulin",
    "total protein": "Total Protein",

    # Lipids
    "ldl": "LDL", "hdl": "HDL", "triglycerides": "Triglycerides",
    "cholesterol": "Total Cholesterol",

    # Liver
    "alt": "ALT", "ast": "AST", "alp": "ALP",
    "bilirubin": "Bilirubin",
    "ast/alt ratio": "AST/ALT Ratio",

    # Other
    "hba1c": "HbA1c",
    "tsh": "TSH",
    "vitamin d": "Vitamin D", "vitamin b12": "Vitamin B12",
}

# ---------------------------------------------------------------------------
# Metadata stop-list
#
# Lab PDFs often include patient metadata, section headers, and form fields
# that superficially look like lab rows (word + number). We reject those
# explicitly. This is not an exhaustive list - it targets the common cases
# seen in real reports.
# ---------------------------------------------------------------------------

METADATA_STOPLIST = {
    # Demographics
    "male", "female", "m", "f", "gender", "sex", "age", "dob", "birth",
    "patient", "patient name", "name", "mrn", "id", "national id",
    # Report metadata
    "date", "report date", "collection date", "received", "reported",
    "printed", "page", "sample", "specimen", "accession",
    "lab", "laboratory", "clinic", "hospital", "physician", "doctor",
    "dr", "provider", "requesting", "ordered by", "verified by",
    # Common headers
    "test", "test name", "analyte", "result", "value", "unit", "units",
    "reference", "reference range", "normal range", "flag", "status",
    "comment", "comments", "note", "notes", "interpretation",
    # Numbers / stats markers
    "total", "count", "range", "min", "max", "low", "high", "normal",
    "abnormal", "borderline", "critical",
    # Arabic labels (in case the PDF has bilingual headers)
    "الاسم", "التاريخ", "العمر", "الجنس", "الطبيب", "المختبر",
    "النتيجة", "الوحدة", "المدى", "طبيعي", "غير طبيعي",
}

# A plausible lab test name:
# - At least 2 characters
# - Contains at least one letter
# - At most 6 words (real test names are short)
# - Not in the metadata stop-list (case-insensitive)
NAME_VALID_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9 /\-\.()]{1,60}$")


RANGE_PATTERN = re.compile(
    r"^\s*(-?\d+(?:\.\d+)?)\s*[-–—to]+\s*(-?\d+(?:\.\d+)?)\s*$", re.I
)
LESS_THAN_PATTERN = re.compile(r"^\s*<\s*(-?\d+(?:\.\d+)?)\s*$")
GREATER_THAN_PATTERN = re.compile(r"^\s*>\s*(-?\d+(?:\.\d+)?)\s*$")
NUMBER_PATTERN = re.compile(r"^-?\d+(?:[.,]\d+)?$")


def _canonicalize(name: str) -> str:
    key = name.strip().lower()
    # Longest-alias-first so "fasting blood sugar" beats "glu"
    for alias, canonical in sorted(TEST_NAME_ALIASES.items(), key=lambda kv: -len(kv[0])):
        if alias in key:
            return canonical
    return name.strip().title()


def _is_number(s: str) -> bool:
    return bool(NUMBER_PATTERN.match(s.strip()))


def _to_float(s: str) -> Optional[float]:
    s = s.strip().replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _parse_range(text: str) -> tuple[Optional[float], Optional[float]]:
    if not text:
        return None, None
    t = text.strip()
    m = RANGE_PATTERN.match(t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = LESS_THAN_PATTERN.match(t)
    if m:
        return None, float(m.group(1))
    m = GREATER_THAN_PATTERN.match(t)
    if m:
        return float(m.group(1)), None
    return None, None


def _is_plausible_lab_name(name: str) -> bool:
    """
    Reject candidate rows whose "test name" is obviously not a lab test:
    metadata fields, headers, demographic values, or junk.
    """
    if not name:
        return False

    stripped = name.strip()
    if len(stripped) < 2:
        return False
    if not NAME_VALID_PATTERN.match(stripped):
        return False

    lowered = stripped.lower()
    if lowered in METADATA_STOPLIST:
        return False

    # Reject strings that look like a date, a range, or a single number
    if re.fullmatch(r"\d+(?:[./\-]\d+)+", stripped):
        return False

    # Very long "names" are usually sentence fragments, not test names
    if len(stripped.split()) > 6:
        return False

    return True


def _looks_like_lab_row(cells: list[str]) -> bool:
    """Heuristic: at least one plausible name token AND at least one numeric
    token (the value)."""
    if len(cells) < 2:
        return False
    has_name = any(_is_plausible_lab_name(c) for c in cells)
    has_number = any(_is_number(c) for c in cells)
    return has_name and has_number


def _pick_test_name(cells: list[str]) -> Optional[str]:
    """Choose the most plausible test name from a row. Prefers cells that
    pass the plausibility check, and among those prefers the first one."""
    for c in cells:
        stripped = c.strip()
        if _is_plausible_lab_name(stripped):
            return stripped
    return None


def _row_to_ingested_row(cells: list[str]) -> Optional[IngestedRow]:
    if not _looks_like_lab_row(cells):
        return None

    name = _pick_test_name(cells)
    if not name:
        return None

    value = None
    unit = ""
    low = None
    high = None
    name_seen = False

    for i, cell in enumerate(cells):
        cell = cell.strip()

        # Skip past the name cell
        if not name_seen:
            if cell == name:
                name_seen = True
            continue

        # First numeric cell = value
        if value is None and _is_number(cell):
            value = _to_float(cell)
            # Peek at the next cell for a unit (non-numeric, short)
            if i + 1 < len(cells):
                nxt = cells[i + 1].strip()
                if (
                    nxt
                    and not _is_number(nxt)
                    and 0 < len(nxt) <= 12
                    and not re.search(r"\d", nxt)  # units rarely have digits
                ):
                    unit = nxt
            continue

        # After the value: look for a reference range
        if value is not None:
            lo, hi = _parse_range(cell)
            if lo is not None or hi is not None:
                low, high = lo, hi
                break

    if value is None:
        return None

    return IngestedRow(
        patient_id="ME",  # overridden by caller
        timestamp=None,
        test_name=name,
        value=value,
        unit=unit,
        reference_low=low,
        reference_high=high,
        source="pdf",
    )


def _extract_rows_from_tables(pdf) -> list[list[str]]:
    rows: list[list[str]] = []
    for page in pdf.pages:
        try:
            tables = page.extract_tables() or []
        except Exception:
            continue
        for table in tables:
            for row in table:
                cleaned = [(c or "").strip() for c in row]
                if any(cleaned):
                    rows.append(cleaned)
    return rows


def _extract_rows_from_text(pdf) -> list[list[str]]:
    """Fallback for PDFs where tables aren't detected as tables. Splits each
    line on 2+ spaces (the most common column separator in lab reports)."""
    rows: list[list[str]] = []
    for page in pdf.pages:
        try:
            text = page.extract_text() or ""
        except Exception:
            continue
        for line in text.split("\n"):
            parts = re.split(r"\s{2,}", line.strip())
            if len(parts) >= 2:
                rows.append(parts)
    return rows


def ingest_pdf(
    file_bytes: bytes,
    patient_id: str = "ME",
    report_date: Optional[str] = None,
) -> IngestionResult:
    """
    Extract lab rows from a PDF.

    patient_id and report_date are supplied by the caller (the API layer
    knows them from the request); PDFs rarely contain a self-identifying
    patient_id that we can trust.
    """
    warnings: list[str] = []

    try:
        pdf = pdfplumber.open(io.BytesIO(file_bytes))
    except Exception as e:
        raise IngestionError(f"Could not open PDF: {e}")

    try:
        raw_rows = _extract_rows_from_tables(pdf)
        extraction_method = "table"
        if len(raw_rows) < 5:
            raw_rows = _extract_rows_from_text(pdf)
            extraction_method = "text-fallback"
            if len(raw_rows) < 5:
                raise IngestionError(
                    "Could not extract enough rows from this PDF. It may be a "
                    "scanned image (OCR needed) or use an unsupported layout."
                )
    finally:
        pdf.close()

    ingested: list[IngestedRow] = []
    rejected = 0
    for cells in raw_rows:
        row = _row_to_ingested_row(cells)
        if row:
            row.patient_id = patient_id
            row.timestamp = report_date
            ingested.append(row)
        else:
            rejected += 1

    if not ingested:
        raise IngestionError(
            "Found text in the PDF but could not identify any lab rows. "
            "Try exporting a CSV from the lab portal if available."
        )

    warnings.append(
        f"Extracted {len(ingested)} row(s) using '{extraction_method}' method"
        + (f" ({rejected} row(s) skipped as metadata or unparseable)" if rejected else "")
        + ". Please verify values and reference ranges before relying on them."
    )

    return IngestionResult(
        rows=ingested,
        warnings=warnings,
        source_type="pdf",
    )