"""
Deterministic analytics. The LLM never performs these calculations itself
(see docs/architecture.md, Section 19) - it only calls these functions as
tools and narrates the results.
"""
from __future__ import annotations

import statistics
from typing import Optional

import numpy as np

from app.schemas.lab import (
    ChangeSummary,
    CorrelationResult,
    LabResultRecord,
    OutlierPoint,
    ResultStatus,
    StatSummary,
)


def compute_statistics(test_name: str, records: list[LabResultRecord]) -> StatSummary:
    if not records:
        raise ValueError(f"No records available for '{test_name}'")

    values = [r.value for r in sorted(records, key=lambda r: r.timestamp)]
    latest = records[-1] if records else None

    return StatSummary(
        test_name=test_name,
        n=len(values),
        mean=round(statistics.fmean(values), 3),
        median=round(statistics.median(values), 3),
        std=round(statistics.pstdev(values), 3) if len(values) > 1 else 0.0,
        min=round(min(values), 3),
        max=round(max(values), 3),
        latest_value=latest.value if latest else None,
        latest_status=latest.status if latest else None,
    )


def compute_change(
    test_name: str, records: list[LabResultRecord], period: str = "all"
) -> ChangeSummary:
    if len(records) < 1:
        raise ValueError(f"No records available for '{test_name}'")

    ordered = sorted(records, key=lambda r: r.timestamp)

    if len(ordered) == 1:
        return ChangeSummary(
            test_name=test_name,
            period=period,
            first_value=ordered[0].value,
            last_value=ordered[0].value,
            absolute_change=0.0,
            percent_change=0.0,
            direction="unchanged",
            data_sufficiency="single point - no trend can be computed",
        )

    first, last = ordered[0], ordered[-1]
    abs_change = round(last.value - first.value, 3)
    pct_change = round((abs_change / first.value) * 100, 2) if first.value != 0 else 0.0
    direction = "increased" if abs_change > 0 else "decreased" if abs_change < 0 else "unchanged"
    sufficiency = "only two data points - trend is indicative, not robust" if len(ordered) == 2 else "sufficient"

    return ChangeSummary(
        test_name=test_name,
        period=period,
        first_value=first.value,
        last_value=last.value,
        absolute_change=abs_change,
        percent_change=pct_change,
        direction=direction,
        data_sufficiency=sufficiency,
    )


def detect_outliers(
    test_name: str, records: list[LabResultRecord], z_threshold: float = 2.0
) -> list[OutlierPoint]:
    if len(records) < 3:
        # Not enough points for a meaningful z-score; return none flagged
        return [OutlierPoint(result=r, z_score=0.0, is_outlier=False) for r in records]

    values = np.array([r.value for r in records], dtype=float)
    mean = values.mean()
    std = values.std()
    if std == 0:
        return [OutlierPoint(result=r, z_score=0.0, is_outlier=False) for r in records]

    z_scores = (values - mean) / std
    return [
        OutlierPoint(result=r, z_score=round(float(z), 3), is_outlier=bool(abs(z) >= z_threshold))
        for r, z in zip(records, z_scores)
    ]


def compute_correlation(
    test_a: str,
    test_b: str,
    records_a: list[LabResultRecord],
    records_b: list[LabResultRecord],
) -> CorrelationResult:
    """Pair records by nearest matching patient+approximate timestamp before
    correlating. This is intentionally conservative: unpaired points are
    dropped rather than interpolated, since fabricating a paired value would
    misrepresent the correlation."""
    by_patient_a = {(r.patient_id, r.timestamp.date()): r.value for r in records_a}
    by_patient_b = {(r.patient_id, r.timestamp.date()): r.value for r in records_b}

    shared_keys = set(by_patient_a) & set(by_patient_b)
    if len(shared_keys) < 3:
        return CorrelationResult(
            test_a=test_a,
            test_b=test_b,
            pearson_r=None,
            n_paired_points=len(shared_keys),
            note="insufficient paired observations (need at least 3) to compute a reliable correlation",
        )

    a_vals = [by_patient_a[k] for k in shared_keys]
    b_vals = [by_patient_b[k] for k in shared_keys]
    r = float(np.corrcoef(a_vals, b_vals)[0, 1])

    return CorrelationResult(
        test_a=test_a,
        test_b=test_b,
        pearson_r=round(r, 3),
        n_paired_points=len(shared_keys),
    )


def category_counts(records: list[LabResultRecord]) -> dict[str, int]:
    counts = {status.value: 0 for status in ResultStatus}
    for r in records:
        counts[r.status.value] += 1
    return counts
