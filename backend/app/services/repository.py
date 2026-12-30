"""
In-memory lab results store.

A real deployment would back this with Postgres (see docs/architecture.md).
Kept in-memory here to keep the MVP scaffold runnable with zero external
services required. Swapping this for a database-backed repository later
should not require changing any API route or agent tool signature.
"""
from __future__ import annotations

from app.schemas.lab import LabResultRecord

_STORE: dict[str, LabResultRecord] = {}


def add_records(records: list[LabResultRecord]) -> None:
    for r in records:
        _STORE[r.id] = r


def clear() -> None:
    _STORE.clear()


def all_records() -> list[LabResultRecord]:
    return sorted(_STORE.values(), key=lambda r: r.timestamp)


def get_by_id(result_id: str) -> LabResultRecord | None:
    return _STORE.get(result_id)


def get_by_test_name(standardized_test_name: str) -> list[LabResultRecord]:
    return sorted(
        (r for r in _STORE.values() if r.standardized_test_name.lower() == standardized_test_name.lower()),
        key=lambda r: r.timestamp,
    )


def distinct_test_names() -> list[str]:
    return sorted({r.standardized_test_name for r in _STORE.values()})
