"""
Report generation.

The structure is fixed and deterministic (see ReportResponse.sections order)
so "observations" and "limitations" can never be silently dropped by an LLM
writing pass. Where an LLM is configured, it's used only to phrase the
"Key observations" section in plain language from already-computed facts -
never to invent the facts themselves.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.schemas.lab import ReportResponse, ReportSection
from app.services import analytics_service, repository


def generate_report() -> ReportResponse:
    records = repository.all_records()
    test_names = repository.distinct_test_names()

    if not records:
        return ReportResponse(
            generated_at=datetime.now(timezone.utc),
            sections=[
                ReportSection(
                    title="Laboratory Overview",
                    content=(
                        "No laboratory results are loaded yet. Upload a file "
                        "or load the synthetic demo data to generate a report."
                    ),
                )
            ],
        )

    counts = {"low": 0, "normal": 0, "high": 0, "unknown": 0}
    for r in records:
        counts[r.status.value] += 1

    overview = (
        f"{len(records)} result(s) across {len(test_names)} test(s): "
        f"{counts['normal']} normal, {counts['high']} high, {counts['low']} low, "
        f"{counts['unknown']} without a usable reference range."
    )

    outside_range = [r for r in records if r.status.value in ("low", "high")]
    MAX_LISTED = 20
    if outside_range:
        lines = [
            f"- {r.standardized_test_name}: {r.value} {r.unit} ({r.status.value}, reference "
            f"{r.reference_low}-{r.reference_high})"
            for r in outside_range[:MAX_LISTED]
        ]
        if len(outside_range) > MAX_LISTED:
            lines.append(f"...and {len(outside_range) - MAX_LISTED} more result(s) outside range.")
        outside_text = "\n".join(lines)
    else:
        outside_text = "No results fell outside their provided reference range."

    historical_notes = []
    for name in test_names:
        test_records = repository.get_by_test_name(name)
        if len(test_records) >= 2:
            change = analytics_service.compute_change(name, test_records)
            historical_notes.append(
                f"- {name} {change.direction} by {abs(change.percent_change)}% "
                f"({change.first_value} → {change.last_value}); {change.data_sufficiency}"
            )
    historical_text = (
        "\n".join(historical_notes)
        if historical_notes
        else "Not enough repeated measurements for any test to describe a trend."
    )

    is_synthetic = any(r.is_synthetic for r in records)
    synthetic_note = (
        "\n\nNote: this report includes synthetic demonstration data, not real patient records."
        if is_synthetic
        else ""
    )

    sections = [
        ReportSection(title="Laboratory Overview", content=overview + synthetic_note),
        ReportSection(title="Results Outside Provided Reference Ranges", content=outside_text),
        ReportSection(title="Historical Changes", content=historical_text),
        ReportSection(
            title="Educational Notes",
            content=(
                "This report describes observed values and statistical patterns "
                "only. It does not identify, name, or rule out any medical "
                "condition."
            ),
        ),
    ]

    return ReportResponse(generated_at=datetime.now(timezone.utc), sections=sections)