from pathlib import Path

import duckdb

from us_accidents.config import Settings
from us_accidents.data.profiling import ColumnSpec, classify_column, profile_source
from us_accidents.data.sources import open_profile_connection


def build_settings(root: Path) -> Settings:
    return Settings(
        project_root=root,
        raw_csv_path=None,
        clean_parquet_path=None,
        interim_dir=root / "data" / "interim",
        processed_dir=root / "data" / "processed",
        artifacts_dir=root / "artifacts",
        reports_dir=root / "reports",
    )


def profile_file(tmp_path: Path, kind: str, path: Path, sample_rows: int | None = None) -> dict:
    settings = build_settings(tmp_path)
    with open_profile_connection(settings, kind, path, sample_rows, 1.0, 2) as connection:
        return profile_source(connection, batch_size=4)


def column_by_name(profile: dict, name: str) -> dict:
    return next(column for column in profile["columns"] if column["column"] == name)


def test_classify_column_uses_native_type_before_name():
    assert classify_column("Junction", "BOOLEAN") == "boolean"
    assert classify_column("Distance(mi)", "DOUBLE") == "numeric"
    assert classify_column("Start_Time", "TIMESTAMP") == "timestamp"
    assert classify_column("Distance(mi)", "VARCHAR") == "numeric_text"
    assert classify_column("Junction", "VARCHAR") == "boolean_text"
    assert classify_column("Start_Time", "VARCHAR") == "timestamp_text"
    assert classify_column("State", "VARCHAR") == "text"


def test_column_spec_quotes_identifiers():
    spec = ColumnSpec("Distance(mi)", "VARCHAR", "numeric_text")
    assert spec.identifier == '"Distance(mi)"'


def test_csv_profile_summary(tmp_path: Path, synthetic_csv: Path):
    profile = profile_file(tmp_path, "csv", synthetic_csv)
    summary = profile["summary"]

    assert summary["rows"] == 40
    assert summary["columns"] == 13
    assert summary["id"]["duplicate_id_rows"] == 1
    assert summary["severity_invalid_or_missing"] == 1
    assert summary["start_time"]["unparsable_count"] == 0
    assert summary["start_time"]["earliest"].startswith("2021-01-10")


def test_csv_severity_distribution_counts(tmp_path: Path, synthetic_csv: Path):
    profile = profile_file(tmp_path, "csv", synthetic_csv)
    counts = {row["severity"]: row["records"] for row in profile["severity_distribution"]}

    assert counts == {"1": 10, "2": 10, "3": 9, "4": 10, "invalid_or_missing": 1}


def test_csv_column_metrics(tmp_path: Path, synthetic_csv: Path):
    profile = profile_file(tmp_path, "csv", synthetic_csv)

    weather = column_by_name(profile, "Weather_Condition")
    temperature = column_by_name(profile, "Temperature(F)")
    distance = column_by_name(profile, "Distance(mi)")
    junction = column_by_name(profile, "Junction")
    start_time = column_by_name(profile, "Start_Time")

    assert weather["unknown_count"] == 4
    assert temperature["null_count"] == 5
    assert distance["zero_count"] == 20
    assert distance["non_numeric_count"] == 0
    assert junction["true_count"] == 14
    assert junction["false_count"] == 26
    assert start_time["extended_format_count"] == 8
    assert start_time["unparsable_count"] == 0


def test_csv_breakdowns_and_categories(tmp_path: Path, synthetic_csv: Path):
    profile = profile_file(tmp_path, "csv", synthetic_csv)

    years = {row["year"] for row in profile["severity_by_year"]}
    sources = {row["source"] for row in profile["severity_by_source"]}
    state_rows = [row for row in profile["top_categories"] if row["column"] == "State"]

    assert years == {2021}
    assert sources == {"Source1", "Source2"}
    assert {row["value"]: row["records"] for row in state_rows} == {"CA": 20, "TX": 20}


def test_parquet_profile_uses_native_types(tmp_path: Path, synthetic_parquet: Path):
    profile = profile_file(tmp_path, "parquet", synthetic_parquet)

    assert profile["summary"]["rows"] == 40
    assert column_by_name(profile, "Junction")["kind"] == "boolean"
    assert column_by_name(profile, "Start_Time")["kind"] == "timestamp"
    assert column_by_name(profile, "Severity")["kind"] == "numeric"
    assert column_by_name(profile, "Junction")["true_count"] == 14
    assert profile["summary"]["severity_invalid_or_missing"] == 1


def test_sample_mode_limits_rows(tmp_path: Path, synthetic_csv: Path):
    profile = profile_file(tmp_path, "csv", synthetic_csv, sample_rows=10)

    assert profile["summary"]["rows"] == 10


def test_full_csv_mode_removes_cache_file(tmp_path: Path, synthetic_csv: Path):
    profile_file(tmp_path, "csv", synthetic_csv)

    leftovers = list((tmp_path / "data" / "interim").glob("profile_cache*"))
    assert leftovers == []


def test_raw_csv_is_not_modified(tmp_path: Path, synthetic_csv: Path):
    before = synthetic_csv.read_bytes()

    profile_file(tmp_path, "csv", synthetic_csv)

    assert synthetic_csv.read_bytes() == before
    assert duckdb.__version__
