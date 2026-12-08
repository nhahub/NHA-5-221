import json
from pathlib import Path

from us_accidents.audit.runner import run_audit
from us_accidents.cli import main
from us_accidents.config import Settings
from us_accidents.data.sources import CACHE_FILE_NAME, open_profile_connection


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


def audit_file(tmp_path: Path, path: Path) -> dict:
    with open_profile_connection(build_settings(tmp_path), "csv", path, None, 1.0, 2) as connection:
        return run_audit(connection, batch_size=8)


def metric(audit: dict, area: str, name: str):
    return next(item["value"] for item in audit["metrics"] if item["area"] == area and item["metric"] == name)


def findings_for(audit: dict, area: str, subject: str, metric_name: str) -> list[dict]:
    return [
        finding
        for finding in audit["findings"]
        if finding["area"] == area and finding["subject"] == subject and finding["metric"] == metric_name
    ]


def test_duplicate_detection(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    assert metric(audit, "duplicates", "duplicate_id_groups") == 2
    assert metric(audit, "duplicates", "identical_duplicate_groups") == 1
    assert metric(audit, "duplicates", "conflicting_duplicate_groups") == 1
    assert metric(audit, "duplicates", "exact_duplicate_extra_rows") == 1
    differing = {row["column"] for row in audit["tables"]["duplicate_column_differences"]}
    assert "Source" in differing or "Start_Time" in differing or "Start_Lat" in differing


def test_timestamp_checks(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    assert metric(audit, "timestamps", "end_before_start") == 1
    assert metric(audit, "timestamps", "start_outside_expected_window") == 0
    assert findings_for(audit, "timestamps", "timestamps", "end_before_start")[0]["status"] == "warn"


def test_coordinate_checks(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    assert metric(audit, "coordinates", "start_invalid_range_count") == 1
    assert metric(audit, "coordinates", "start_zero_pair_count") == 1
    assert metric(audit, "coordinates", "start_outside_united_states_box_count") == 2
    assert metric(audit, "coordinates", "end_null_count") == 31
    assert findings_for(audit, "coordinates", "Start coordinates", "invalid_range_rows")[0]["status"] == "fail"
    assert findings_for(audit, "coordinates", "End coordinates", "null_rows")[0]["status"] == "info"


def test_severity_and_numeric_rules(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    assert findings_for(audit, "severity", "Severity", "invalid_or_missing_rows")[0]["value"] == 1
    assert findings_for(audit, "severity", "Severity", "invalid_or_missing_rows")[0]["status"] == "fail"
    rules = {row["column"]: row for row in audit["tables"]["numeric_rules"]}
    assert rules["Temperature(F)"]["above_max"] == 1
    assert rules["Humidity(%)"]["above_max"] == 1
    assert metric(audit, "numeric_ranges", "zero_distance_rows") == 31
    assert metric(audit, "numeric_ranges", "zero_distance_pct") == round(100 * 31 / 60, 4)


def test_missing_values_and_groups(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    rows = {row["column"]: row for row in audit["tables"]["missing_values"]}
    assert rows["Weather_Condition"]["unknown_count"] == 7
    assert rows["Temperature(F)"]["null_count"] == 9
    assert rows["End_Lat"]["missing_total"] == 31
    dimensions = {row["dimension"] for row in audit["tables"]["missing_by_group"]}
    assert dimensions == {"year", "source", "state", "severity"}


def test_category_and_text_checks(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    variants = audit["tables"]["normalization_variants"]
    city_variants = [row for row in variants if row["column"] == "City"]
    assert len(city_variants) == 1
    assert city_variants[0]["variant_count"] == 3
    wind_variants = [row for row in variants if row["column"] == "Wind_Direction"]
    assert len(wind_variants) == 1
    hygiene = {row["column"]: row for row in audit["tables"]["text_hygiene"]}
    assert hygiene["City"]["padded_count"] == 1
    patterns = {(row["column"], row["pattern"]) for row in audit["tables"]["format_patterns"]}
    assert ("Zipcode", "99999") in patterns
    assert ("Zipcode", "99999-9999") in patterns
    assert ("Zipcode", "aaa") in patterns
    assert ("Start_Time", "9999-99-99 99:99:99.999999999") in patterns


def test_schema_reports_missing_expected_columns(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    missing = findings_for(audit, "schema", "columns", "missing_expected_columns")[0]
    assert missing["status"] == "fail"
    assert "Street" in missing["value"]
    assert audit["status_counts"]["fail"] >= 3


def test_coverage_tables(tmp_path: Path, audit_csv: Path):
    audit = audit_file(tmp_path, audit_csv)

    by_source = {row["source"]: row for row in audit["tables"]["coverage_by_source"]}
    assert set(by_source) == {"Source1", "Source2"}
    assert sum(row["records"] for row in audit["tables"]["coverage_by_state"]) == 60


def test_audit_command_writes_reports(tmp_path: Path, monkeypatch, audit_csv: Path):
    monkeypatch.setenv("US_ACCIDENTS_RAW_CSV", str(audit_csv))
    monkeypatch.setenv("US_ACCIDENTS_CLEAN_PARQUET", "")
    monkeypatch.setenv("US_ACCIDENTS_INTERIM_DIR", str(tmp_path / "interim"))
    monkeypatch.setenv("US_ACCIDENTS_REPORTS_DIR", str(tmp_path / "reports"))

    exit_code = main(["audit", "--memory-limit-gib", "1", "--threads", "2"])

    output_dir = tmp_path / "reports" / "data_quality" / "audit"
    assert exit_code == 0
    for name in (
        "data_quality_audit.md",
        "validation_summary.json",
        "audit_findings.csv",
        "quality_metrics.csv",
        "missing_values.csv",
        "missing_by_group.csv",
        "severity_distribution.csv",
        "duplicate_ids.csv",
        "coordinate_checks.csv",
    ):
        assert (output_dir / name).is_file()
    summary = json.loads((output_dir / "validation_summary.json").read_text(encoding="utf-8"))
    assert summary["rows"] == 60
    assert summary["metadata"]["mode"] == "full"
    assert not list((tmp_path / "interim").glob("profile_cache*"))


def test_audit_sample_mode_uses_sample_folder(tmp_path: Path, monkeypatch, audit_csv: Path):
    monkeypatch.setenv("US_ACCIDENTS_RAW_CSV", str(audit_csv))
    monkeypatch.setenv("US_ACCIDENTS_CLEAN_PARQUET", "")
    monkeypatch.setenv("US_ACCIDENTS_INTERIM_DIR", str(tmp_path / "interim"))
    monkeypatch.setenv("US_ACCIDENTS_REPORTS_DIR", str(tmp_path / "reports"))

    assert main(["audit", "--sample-rows", "20", "--memory-limit-gib", "1"]) == 0

    summary_path = tmp_path / "reports" / "data_quality" / "sample" / "audit" / "validation_summary.json"
    assert json.loads(summary_path.read_text(encoding="utf-8"))["rows"] == 20


def test_audit_fails_without_configured_csv(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("US_ACCIDENTS_RAW_CSV", "")
    monkeypatch.setenv("US_ACCIDENTS_REPORTS_DIR", str(tmp_path / "reports"))
    monkeypatch.setenv("US_ACCIDENTS_INTERIM_DIR", str(tmp_path / "interim"))

    assert main(["audit"]) == 1


def test_keep_cache_is_reused_and_invalidated(tmp_path: Path, audit_csv: Path):
    settings = build_settings(tmp_path)
    cache_path = settings.interim_dir / CACHE_FILE_NAME

    with open_profile_connection(settings, "csv", audit_csv, None, 1.0, 2, keep_cache=True) as connection:
        assert connection.execute("SELECT count(*) FROM source").fetchone()[0] == 60
    assert cache_path.exists()
    modified_time = cache_path.stat().st_mtime_ns

    with open_profile_connection(settings, "csv", audit_csv, None, 1.0, 2, keep_cache=True) as connection:
        assert connection.execute("SELECT count(*) FROM source").fetchone()[0] == 60
    assert cache_path.stat().st_mtime_ns >= modified_time

    with audit_csv.open("a", encoding="utf-8") as handle:
        handle.write("A-999,Source1,1,2021-01-10 08:00:00\n")
    with open_profile_connection(settings, "csv", audit_csv, None, 1.0, 2, keep_cache=True) as connection:
        assert connection.execute("SELECT count(*) FROM source").fetchone()[0] == 61

    with open_profile_connection(settings, "csv", audit_csv, None, 1.0, 2) as connection:
        assert connection.execute("SELECT count(*) FROM source").fetchone()[0] == 61
    assert not cache_path.exists()


def test_clear_cache_command(tmp_path: Path, monkeypatch, audit_csv: Path):
    monkeypatch.setenv("US_ACCIDENTS_INTERIM_DIR", str(tmp_path / "interim"))
    monkeypatch.setenv("US_ACCIDENTS_RAW_CSV", str(audit_csv))
    settings = build_settings(tmp_path)
    settings.interim_dir.mkdir(parents=True)
    (settings.interim_dir / CACHE_FILE_NAME).write_bytes(b"x")
    monkeypatch.setenv("US_ACCIDENTS_INTERIM_DIR", str(settings.interim_dir))

    assert main(["clear-cache"]) == 0
    assert not (settings.interim_dir / CACHE_FILE_NAME).exists()
