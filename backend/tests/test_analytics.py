from datetime import datetime, timedelta, timezone

from app.schemas.lab import LabResultRecord, ResultStatus
from app.services import analytics_service


def _record(value, days_ago, low=70, high=100):
    if value < low:
        status = ResultStatus.LOW
    elif value > high:
        status = ResultStatus.HIGH
    else:
        status = ResultStatus.NORMAL

    return LabResultRecord(
        id=f"id-{days_ago}",
        patient_id="P1",
        timestamp=datetime.now(timezone.utc) - timedelta(days=days_ago),
        test_name="Glucose",
        standardized_test_name="Glucose",
        value=value,
        unit="mg/dL",
        reference_low=low,
        reference_high=high,
        status=status,
        source="upload",
    )


def test_compute_statistics_basic():
    records = [_record(90, 10), _record(95, 5), _record(100, 0)]
    summary = analytics_service.compute_statistics("Glucose", records)
    assert summary.n == 3
    assert summary.latest_value == 100
    assert summary.mean == 95.0


def test_compute_change_direction():
    records = [_record(80, 10), _record(100, 0)]
    change = analytics_service.compute_change("Glucose", records)
    assert change.direction == "increased"
    assert change.absolute_change == 20
    assert change.data_sufficiency == "only two data points - trend is indicative, not robust"


def test_compute_change_single_point():
    records = [_record(90, 0)]
    change = analytics_service.compute_change("Glucose", records)
    assert change.direction == "unchanged"
    assert "single point" in change.data_sufficiency


def test_detect_outliers_flags_extreme_value():
    records = [_record(90, 5), _record(92, 4), _record(91, 3), _record(300, 0)]
    outliers = analytics_service.detect_outliers("Glucose", records, z_threshold=1.5)
    assert any(o.is_outlier and o.result.value == 300 for o in outliers)


def test_correlation_insufficient_data_returns_note():
    a = [_record(90, 1)]
    b = [_record(20, 1, low=7, high=20)]
    result = analytics_service.compute_correlation("Glucose", "BUN", a, b)
    assert result.pearson_r is None
    assert "insufficient" in result.note


def test_category_counts():
    records = [_record(90, 5), _record(40, 4), _record(150, 3)]
    counts = analytics_service.category_counts(records)
    assert counts["normal"] == 1
    assert counts["low"] == 1
    assert counts["high"] == 1