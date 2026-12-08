import json
from pathlib import Path

from us_accidents.cli import main


def configure_environment(monkeypatch, root: Path, raw_csv: Path | None, parquet: Path | None) -> None:
    monkeypatch.setenv("US_ACCIDENTS_RAW_CSV", str(raw_csv) if raw_csv else "")
    monkeypatch.setenv("US_ACCIDENTS_CLEAN_PARQUET", str(parquet) if parquet else "")
    monkeypatch.setenv("US_ACCIDENTS_INTERIM_DIR", str(root / "interim"))
    monkeypatch.setenv("US_ACCIDENTS_REPORTS_DIR", str(root / "reports"))


def test_profile_all_writes_expected_reports(tmp_path, monkeypatch, synthetic_csv, synthetic_parquet):
    configure_environment(monkeypatch, tmp_path, synthetic_csv, synthetic_parquet)

    exit_code = main(["profile", "--threads", "2", "--memory-limit-gib", "1"])

    output_dir = tmp_path / "reports" / "data_quality"
    assert exit_code == 0
    for label in ("raw_csv", "clean_parquet"):
        for name in (
            f"data_profile_{label}.json",
            f"column_profile_{label}.csv",
            f"severity_distribution_{label}.csv",
            f"severity_by_year_{label}.csv",
            f"severity_by_source_{label}.csv",
            f"top_categories_{label}.csv",
            f"profile_report_{label}.md",
        ):
            assert (output_dir / name).is_file()
    assert (output_dir / "inventory.json").is_file()
    assert (output_dir / "schema_comparison.csv").is_file()
    payload = json.loads((output_dir / "data_profile_raw_csv.json").read_text(encoding="utf-8"))
    assert payload["metadata"]["mode"] == "full"


def test_sample_mode_writes_to_sample_folder(tmp_path, monkeypatch, synthetic_csv):
    configure_environment(monkeypatch, tmp_path, synthetic_csv, None)

    exit_code = main(["profile", "--dataset", "csv", "--sample-rows", "10", "--memory-limit-gib", "1"])

    sample_dir = tmp_path / "reports" / "data_quality" / "sample"
    assert exit_code == 0
    payload = json.loads((sample_dir / "data_profile_raw_csv.json").read_text(encoding="utf-8"))
    assert payload["metadata"]["mode"] == "sample"
    assert payload["summary"]["rows"] == 10
    assert not (tmp_path / "reports" / "data_quality" / "data_profile_raw_csv.json").exists()


def test_profile_fails_when_file_is_missing(tmp_path, monkeypatch):
    configure_environment(monkeypatch, tmp_path, tmp_path / "missing.csv", None)

    assert main(["profile", "--dataset", "csv"]) == 1


def test_profile_fails_when_nothing_is_configured(tmp_path, monkeypatch):
    configure_environment(monkeypatch, tmp_path, None, None)

    assert main(["profile"]) == 1


def test_inventory_reports_schema_differences(tmp_path, monkeypatch, synthetic_csv, synthetic_parquet):
    configure_environment(monkeypatch, tmp_path, synthetic_csv, synthetic_parquet)

    assert main(["inventory"]) == 0

    inventory = json.loads((tmp_path / "reports" / "data_quality" / "inventory.json").read_text(encoding="utf-8"))
    assert inventory["clean_parquet"]["rows"] == 40
    assert inventory["schema_comparison"]["only_in_parquet"] == ["Year"]
    assert inventory["schema_comparison"]["only_in_csv"] == []
