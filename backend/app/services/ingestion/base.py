"""
Base interface for all ingestor types.

Every ingestor takes raw bytes (or a URL) and returns a normalized list of
dicts matching the LabResultRecord schema (minus `id` and `status`, which
are assigned by the caller). This keeps the dispatcher and API layer
agnostic to whether the source was CSV, Excel, PDF, or a URL.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class IngestedRow:
    patient_id: str
    timestamp: Optional[str]  # ISO string or None
    test_name: str
    value: float
    unit: str = ""
    reference_low: Optional[float] = None
    reference_high: Optional[float] = None
    specimen_type: str = "blood"
    source: str = "upload"


@dataclass
class IngestionResult:
    rows: list[IngestedRow] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    unrecognized_columns: list[str] = field(default_factory=list)
    source_type: str = "unknown"  # csv | excel | pdf | url


class IngestionError(Exception):
    """Raised when an ingestor cannot parse the input."""
    pass