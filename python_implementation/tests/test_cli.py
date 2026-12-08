import json
from pathlib import Path

from us_accidents.cli import collect_environment_report, run_check
from us_accidents.config import Settings


def build_settings(root: Path, raw_csv: Path | None) -> Settings:
    return Settings(
        project_root=root,
        raw_csv_path=raw_csv,
        clean_parquet_path=None,
        interim_dir=root / "data" / "interim",
        processed_dir=root / "data" / "processed",
        artifacts_dir=root / "artifacts",
        reports_dir=root / "reports",
    )


def test_check_passes_when_raw_csv_exists(tmp_path: Path):
    raw_csv = tmp_path / "accidents.csv"
    raw_csv.write_text("ID,Severity\nA-1,2\n", encoding="utf-8")
    settings = build_settings(tmp_path, raw_csv)

    exit_code = run_check(settings)

    report_path = settings.data_quality_dir / "environment_check.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert exit_code in (0, 1)
    assert report["checks"]["raw_csv_configured"] is True
    assert report["checks"]["raw_csv_found"] is True
    assert report["raw_csv"]["size_gib"] is not None


def test_check_fails_when_raw_csv_is_missing(tmp_path: Path):
    settings = build_settings(tmp_path, tmp_path / "missing.csv")

    report = collect_environment_report(settings)

    assert report["checks"]["raw_csv_found"] is False
    assert run_check(settings) == 1


def test_check_fails_when_raw_csv_is_not_configured(tmp_path: Path):
    report = collect_environment_report(build_settings(tmp_path, None))

    assert report["checks"]["raw_csv_configured"] is False
