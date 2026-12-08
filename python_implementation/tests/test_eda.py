import io
import tokenize
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from eda_data import ROW_COUNT, build_eda_frame
from us_accidents.cleaning.rules import OUTPUT_FILE_NAME
from us_accidents.cli import main
from us_accidents.eda.relationships import cramers_v_corrected

SOURCE_DIRECTORY = Path(__file__).resolve().parents[1] / "src" / "us_accidents"


def configure_environment(patch, root: Path, raw_csv: Path | None) -> None:
    patch.setenv("US_ACCIDENTS_RAW_CSV", str(raw_csv) if raw_csv else "")
    patch.setenv("US_ACCIDENTS_CLEAN_PARQUET", "")
    patch.setenv("US_ACCIDENTS_INTERIM_DIR", str(root / "interim"))
    patch.setenv("US_ACCIDENTS_PROCESSED_DIR", str(root / "processed"))
    patch.setenv("US_ACCIDENTS_REPORTS_DIR", str(root / "reports"))


@pytest.fixture(scope="module")
def eda_outputs(tmp_path_factory):
    root = tmp_path_factory.mktemp("eda_run")
    raw_csv = root / "accidents.csv"
    build_eda_frame().to_csv(raw_csv, index=False)
    with pytest.MonkeyPatch.context() as patch:
        configure_environment(patch, root, raw_csv)
        clean_code = main(["clean", "--memory-limit-gib", "1", "--threads", "2"])
        eda_code = main(["eda", "--memory-limit-gib", "1", "--threads", "2"])
    frame = pd.read_parquet(root / "processed" / OUTPUT_FILE_NAME)
    return {
        "clean_code": clean_code,
        "eda_code": eda_code,
        "frame": frame,
        "report_dir": root / "reports" / "eda",
        "figure_dir": root / "reports" / "figures",
        "root": root,
    }


def table(outputs: dict, name: str) -> pd.DataFrame:
    return pd.read_csv(outputs["report_dir"] / "tables" / f"{name}.csv", dtype={"value": str})


def test_eda_command_succeeds_and_writes_outputs(eda_outputs):
    assert eda_outputs["clean_code"] == 0
    assert eda_outputs["eda_code"] == 0
    for name in ("eda_report.md", "eda_summary.json", "verified_insights.md", "verified_insights.csv", "figure_index.csv"):
        assert (eda_outputs["report_dir"] / name).is_file()
    figures = sorted(eda_outputs["figure_dir"].glob("*.png"))
    assert len(figures) == 25
    assert all(path.stat().st_size > 5000 for path in figures)


def test_figure_index_lists_every_figure_file(eda_outputs):
    index = pd.read_csv(eda_outputs["report_dir"] / "figure_index.csv")
    assert len(index) == 25
    for row in index.itertuples():
        assert (eda_outputs["figure_dir"] / row.file_name).is_file()
        assert isinstance(row.description, str) and len(row.description) > 20


def test_severity_overall_matches_processed_file(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "severity_overall").set_index("severity")
    expected = frame["Severity"].value_counts()
    assert int(result["records"].sum()) == len(frame) == ROW_COUNT
    for severity, records in expected.items():
        assert int(result.loc[severity, "records"]) == records
    assert result["share_pct"].sum() == pytest.approx(100.0, abs=0.01)


def test_records_by_year_and_mix_match_pandas(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "by_year").set_index("year")
    grouped = frame.groupby("Year")
    for year, group in grouped:
        assert int(result.loc[year, "records"]) == len(group)
        expected = 100 * (group["Severity"] >= 3).mean()
        assert result.loc[year, "severity_3_4_pct"] == pytest.approx(expected, abs=0.001)


def test_hour_and_weekend_table_matches_pandas(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "by_hour_weekend")
    assert int(result["records"].sum()) == len(frame)
    weekend_total = int(result[result["is_weekend"]]["records"].sum())
    assert weekend_total == int(frame["IsWeekend"].sum())


def test_band_tables_cover_every_record_exactly_once(eda_outputs):
    frame = eda_outputs["frame"]
    bands = table(eda_outputs, "weather_band_severity")
    for variable, group in bands.groupby("variable"):
        assert int(group["records"].sum()) == len(frame), variable
    missing = bands[(bands["variable"] == "Temperature(F)") & (bands["band"] == "Missing")]["records"].sum()
    assert int(missing) == int(frame["Temperature(F)"].isna().sum())


def test_road_feature_table_covers_every_record(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "road_feature_severity")
    for feature, group in result.groupby("feature"):
        assert int(group["records"].sum()) == len(frame), feature
    junction = result[(result["feature"] == "Junction") & (result["value"] == "True")]["records"].iloc[0]
    assert int(junction) == int(frame["Junction"].sum())


def test_city_concentration_matches_largest_city(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "city_concentration")
    largest = frame.groupby(["State", "City"]).size().max()
    assert int(result[result["top_cities"] == 1]["records"].iloc[0]) == largest
    shares = result["share_of_records_with_city_pct"].tolist()
    assert shares == sorted(shares)


def test_zero_distance_follows_source_pattern(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "zero_distance_by_year_source")
    source2 = result[result["source"] == "Source2"]
    assert (source2["zero_distance_pct"] == 100.0).all()
    assert int(result["zero_distance"].sum()) == int((frame["Distance(mi)"] < 0.0001).sum())


def test_duration_summary_matches_pandas(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "duration_by_severity")
    overall = result[result["severity"] == "All"].iloc[0]
    assert overall["median"] == pytest.approx(frame["Duration_min"].median(), abs=0.01)
    assert int(overall["records"]) == int(frame["Duration_min"].notna().sum())


def test_numeric_correlation_matches_pandas(eda_outputs):
    frame = eda_outputs["frame"]
    result = table(eda_outputs, "numeric_correlation")
    pair = result[(result["variable_a"] == "Distance(mi)") & (result["variable_b"] == "Duration_min")]["pearson_r"].iloc[0]
    expected = frame["Distance(mi)"].corr(frame["Duration_min"])
    assert pair == pytest.approx(expected, abs=1e-6)
    diagonal = result[result["variable_a"] == result["variable_b"]]["pearson_r"]
    assert (diagonal == 1.0).all()


def test_association_table_is_sorted_and_detects_source_effect(eda_outputs):
    result = table(eda_outputs, "severity_association")
    values = result["cramers_v_corrected"].tolist()
    assert values == sorted(values, reverse=True)
    source_value = result[result["variable"] == "Source"]["cramers_v_corrected"].iloc[0]
    wind_value = result[result["variable"] == "Wind_Dir_Bucket"]["cramers_v_corrected"].iloc[0]
    assert source_value > 0.1
    assert wind_value < 0.05
    roles = result.set_index("variable")["role"]
    assert roles["Source"] == "collection_process"
    assert roles["Weather_Bucket"] == "context"


def test_every_insight_points_to_existing_evidence(eda_outputs):
    insights = pd.read_csv(eda_outputs["report_dir"] / "verified_insights.csv")
    assert len(insights) >= 15
    assert insights["insight_id"].is_unique
    for row in insights.itertuples():
        assert len(row.statement) > 40
        for name in str(row.evidence_table).split(","):
            assert (eda_outputs["report_dir"] / "tables" / name.strip()).is_file(), name
        if isinstance(row.figure, str) and row.figure:
            assert (eda_outputs["figure_dir"] / row.figure).is_file(), row.figure


def test_insight_numbers_agree_with_tables(eda_outputs):
    insights = pd.read_csv(eda_outputs["report_dir"] / "verified_insights.csv").set_index("insight_id")
    total = f"{len(eda_outputs['frame']):,}"
    assert total in insights.loc["scope", "statement"]
    shares = table(eda_outputs, "severity_overall")
    majority = shares.loc[shares["records"].idxmax()]
    assert f"{majority['share_pct']:.2f}%" in insights.loc["severity_imbalance", "statement"]


def test_insights_avoid_causal_and_risk_claims(eda_outputs):
    text = (eda_outputs["report_dir"] / "verified_insights.md").read_text(encoding="utf-8").lower()
    for phrase in ("causes", "caused by", "more dangerous", "fatal", "risk of"):
        assert phrase not in text


def test_report_contains_interpretation_rules_and_tables(eda_outputs):
    text = (eda_outputs["report_dir"] / "eda_report.md").read_text(encoding="utf-8")
    assert "## Interpretation rules" in text
    assert "### severity_association" in text
    assert "not rates" in text


def test_skip_figures_still_writes_tables_and_insights(tmp_path, monkeypatch):
    raw_csv = tmp_path / "accidents.csv"
    build_eda_frame(1500, seed=3).to_csv(raw_csv, index=False)
    configure_environment(monkeypatch, tmp_path, raw_csv)
    assert main(["clean", "--memory-limit-gib", "1", "--threads", "2"]) == 0
    assert main(["eda", "--skip-figures", "--memory-limit-gib", "1", "--threads", "2"]) == 0
    assert not list((tmp_path / "reports" / "figures").glob("*.png"))
    assert (tmp_path / "reports" / "eda" / "tables" / "by_year.csv").is_file()


def test_eda_fails_clearly_without_processed_file(tmp_path, monkeypatch, capsys):
    configure_environment(monkeypatch, tmp_path, None)
    assert main(["eda"]) == 1
    assert "processed file not found" in capsys.readouterr().out


def test_eda_fails_clearly_when_columns_are_missing(tmp_path, monkeypatch, capsys):
    configure_environment(monkeypatch, tmp_path, None)
    target = tmp_path / "processed"
    target.mkdir()
    pd.DataFrame({"ID": ["A-1"], "Severity": [2]}).to_parquet(target / OUTPUT_FILE_NAME)
    assert main(["eda", "--skip-figures"]) == 1
    assert "lacks columns" in capsys.readouterr().out


def test_sample_mode_writes_to_sample_folders(tmp_path, monkeypatch):
    raw_csv = tmp_path / "accidents.csv"
    build_eda_frame(1200, seed=5).to_csv(raw_csv, index=False)
    configure_environment(monkeypatch, tmp_path, raw_csv)
    assert main(["clean", "--sample-rows", "800", "--memory-limit-gib", "1", "--threads", "2"]) == 0
    assert main(["eda", "--sample", "--skip-figures", "--memory-limit-gib", "1", "--threads", "2"]) == 0
    assert (tmp_path / "reports" / "eda" / "sample" / "eda_summary.json").is_file()
    assert not (tmp_path / "reports" / "eda" / "eda_summary.json").exists()


def test_cramers_v_is_one_for_perfect_association():
    counts = np.array([[1000, 0, 0, 0], [0, 1000, 0, 0], [0, 0, 1000, 0], [0, 0, 0, 1000]], dtype=float)
    assert cramers_v_corrected(counts)["cramers_v_corrected"] == pytest.approx(1.0, abs=0.01)


def test_cramers_v_is_zero_for_independent_variables():
    counts = np.outer([100, 200, 300], [10, 20, 30, 40]).astype(float)
    assert cramers_v_corrected(counts)["cramers_v_corrected"] == pytest.approx(0.0, abs=1e-9)


def test_cramers_v_handles_single_category():
    result = cramers_v_corrected(np.array([[10, 20, 30, 40]], dtype=float))
    assert result["cramers_v_corrected"] == 0.0


def test_source_files_contain_no_comments_or_docstrings():
    import ast

    offenders = []
    for path in SOURCE_DIRECTORY.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                offenders.append(f"{path.name}:{token.start[0]} comment")
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and ast.get_docstring(node):
                offenders.append(f"{path.name} docstring")
    assert not offenders


def test_notebook_is_valid_and_has_no_code_comments():
    import json

    notebook_path = Path(__file__).resolve().parents[1] / "notebooks" / "04_exploratory_data_analysis.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    assert notebook["nbformat"] == 4
    code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
    assert code_cells
    for cell in code_cells:
        assert not any(line.lstrip().startswith("#") for line in cell["source"])


def test_duckdb_limits_are_read_from_environment(tmp_path, monkeypatch):
    from us_accidents.config import load_settings

    monkeypatch.setenv("US_ACCIDENTS_DUCKDB_MEMORY_GIB", "12.5")
    monkeypatch.setenv("US_ACCIDENTS_DUCKDB_THREADS", "6")
    settings = load_settings(tmp_path)
    assert settings.duckdb_memory_limit_gib == 12.5
    assert settings.duckdb_threads == 6
    monkeypatch.setenv("US_ACCIDENTS_DUCKDB_MEMORY_GIB", "")
    assert load_settings(tmp_path).duckdb_memory_limit_gib is None
