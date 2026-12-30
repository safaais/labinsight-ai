import io

from app.schemas.lab import ResultStatus
from app.services import data_service


def test_standardize_test_name_handles_synonyms():
    assert data_service.standardize_test_name("Hb") == "Hemoglobin"
    assert data_service.standardize_test_name("HGB") == "Hemoglobin"
    assert data_service.standardize_test_name("Haemoglobin") == "Hemoglobin"


def test_standardize_test_name_passthrough_for_unknown():
    assert data_service.standardize_test_name("Some Custom Test") == "Some Custom Test"


def test_classify_status_without_reference_range_is_unknown():
    assert data_service.classify_status(100, None, None) == ResultStatus.UNKNOWN


def test_classify_status_low_normal_high():
    assert data_service.classify_status(5, 10, 20) == ResultStatus.LOW
    assert data_service.classify_status(15, 10, 20) == ResultStatus.NORMAL
    assert data_service.classify_status(25, 10, 20) == ResultStatus.HIGH


def test_parse_csv_upload_valid_rows():
    csv_content = (
        "patient_id,timestamp,test_name,value,unit,reference_low,reference_high\n"
        "P1,2026-01-01,Hb,13.2,g/dL,12,16\n"
        "P1,2026-04-01,Hb,12.5,g/dL,12,16\n"
    )
    result = data_service.parse_csv_upload(csv_content.encode("utf-8"))
    assert result.accepted == 2
    assert result.rejected == 0
    assert result.results[0].standardized_test_name == "Hemoglobin"


def test_parse_csv_upload_missing_required_column():
    csv_content = "patient_id,value\nP1,13.2\n"
    result = data_service.parse_csv_upload(csv_content.encode("utf-8"))
    assert result.accepted == 0
    assert any("Missing required column" in w for w in result.warnings)


def test_parse_csv_upload_no_reference_range_is_unknown_status():
    csv_content = "patient_id,test_name,value\nP1,Hb,13.2\n"
    result = data_service.parse_csv_upload(csv_content.encode("utf-8"))
    assert result.accepted == 1
    assert result.results[0].status == ResultStatus.UNKNOWN
