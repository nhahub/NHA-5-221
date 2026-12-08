from pathlib import Path

from us_accidents.config import load_settings


def test_settings_read_paths_from_env_file(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("US_ACCIDENTS_RAW_CSV", raising=False)
    monkeypatch.delenv("US_ACCIDENTS_CLEAN_PARQUET", raising=False)
    raw_csv = tmp_path / "raw folder" / "accidents.csv"
    (tmp_path / ".env").write_text(f"US_ACCIDENTS_RAW_CSV={raw_csv}\n", encoding="utf-8")

    settings = load_settings(tmp_path)

    assert settings.raw_csv_path == raw_csv
    assert settings.clean_parquet_path is None


def test_settings_default_directories_are_inside_project(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("US_ACCIDENTS_INTERIM_DIR", raising=False)
    monkeypatch.delenv("US_ACCIDENTS_REPORTS_DIR", raising=False)

    settings = load_settings(tmp_path)

    assert settings.interim_dir == (tmp_path / "data" / "interim").resolve()
    assert settings.data_quality_dir == (tmp_path / "reports").resolve() / "data_quality"


def test_empty_raw_path_is_treated_as_unconfigured(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("US_ACCIDENTS_RAW_CSV", raising=False)
    (tmp_path / ".env").write_text("US_ACCIDENTS_RAW_CSV=\n", encoding="utf-8")

    assert load_settings(tmp_path).raw_csv_path is None
