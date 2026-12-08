import ast
import io
import json
import tokenize
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

from us_accidents.ml import association, coverage, dataset, feature_policy as policy, leakage, settings, validation
from us_accidents.ml.__main__ import main
from us_accidents.ml.report import markdown_table

OUTPUT_SCHEMA = [
    ("ID", "VARCHAR"),
    ("Source", "VARCHAR"),
    ("Severity", "INTEGER"),
    ("Start_Time", "TIMESTAMP"),
    ("End_Time", "TIMESTAMP"),
    ("Weather_Timestamp", "TIMESTAMP"),
    ("Year", "SMALLINT"),
    ("Month", "SMALLINT"),
    ("Month_Name", "VARCHAR"),
    ("Day", "SMALLINT"),
    ("Hour", "SMALLINT"),
    ("DayOfWeek", "SMALLINT"),
    ("Day_Name", "VARCHAR"),
    ("IsWeekend", "BOOLEAN"),
    ("Quarter", "SMALLINT"),
    ("Time_Of_Day", "VARCHAR"),
    ("Hour_Sin", "DOUBLE"),
    ("Hour_Cos", "DOUBLE"),
    ("DayOfWeek_Sin", "DOUBLE"),
    ("DayOfWeek_Cos", "DOUBLE"),
    ("Month_Sin", "DOUBLE"),
    ("Month_Cos", "DOUBLE"),
    ("Start_Lat", "DOUBLE"),
    ("Start_Lng", "DOUBLE"),
    ("End_Lat", "DOUBLE"),
    ("End_Lng", "DOUBLE"),
    ("Street", "VARCHAR"),
    ("City", "VARCHAR"),
    ("County", "VARCHAR"),
    ("State", "VARCHAR"),
    ("Zipcode", "VARCHAR"),
    ("Country", "VARCHAR"),
    ("Timezone", "VARCHAR"),
    ("Airport_Code", "VARCHAR"),
    ("Distance(mi)", "DOUBLE"),
    ("Duration_min", "DOUBLE"),
    ("Temperature(F)", "DOUBLE"),
    ("Wind_Chill(F)", "DOUBLE"),
    ("Humidity(%)", "DOUBLE"),
    ("Pressure(in)", "DOUBLE"),
    ("Visibility(mi)", "DOUBLE"),
    ("Wind_Speed(mph)", "DOUBLE"),
    ("Precipitation(in)", "DOUBLE"),
    ("Wind_Direction", "VARCHAR"),
    ("Wind_Dir_Bucket", "VARCHAR"),
    ("Weather_Condition", "VARCHAR"),
    ("Weather_Bucket", "VARCHAR"),
    ("Weather_Age_Min", "DOUBLE"),
    ("Amenity", "BOOLEAN"),
    ("Bump", "BOOLEAN"),
    ("Crossing", "BOOLEAN"),
    ("Give_Way", "BOOLEAN"),
    ("Junction", "BOOLEAN"),
    ("No_Exit", "BOOLEAN"),
    ("Railway", "BOOLEAN"),
    ("Roundabout", "BOOLEAN"),
    ("Station", "BOOLEAN"),
    ("Stop", "BOOLEAN"),
    ("Traffic_Calming", "BOOLEAN"),
    ("Traffic_Signal", "BOOLEAN"),
    ("Turning_Loop", "BOOLEAN"),
    ("Road_Feature_Count", "SMALLINT"),
    ("Road_Feature_Unknown_Count", "SMALLINT"),
    ("Sunrise_Sunset", "VARCHAR"),
    ("Civil_Twilight", "VARCHAR"),
    ("Nautical_Twilight", "VARCHAR"),
    ("Astronomical_Twilight", "VARCHAR"),
    ("Temperature_Missing", "BOOLEAN"),
    ("Wind_Chill_Missing", "BOOLEAN"),
    ("Humidity_Missing", "BOOLEAN"),
    ("Pressure_Missing", "BOOLEAN"),
    ("Visibility_Missing", "BOOLEAN"),
    ("Wind_Speed_Missing", "BOOLEAN"),
    ("Precipitation_Missing", "BOOLEAN"),
    ("Weather_Condition_Missing", "BOOLEAN"),
    ("Wind_Direction_Missing", "BOOLEAN"),
    ("Sunrise_Sunset_Missing", "BOOLEAN"),
    ("Weather_Timestamp_Missing", "BOOLEAN"),
    ("End_Coordinates_Missing", "BOOLEAN"),
    ("Flag_End_Before_Start", "BOOLEAN"),
    ("Flag_Duplicate_ID_Conflict", "BOOLEAN"),
    ("Flag_Same_Event_Other_ID", "BOOLEAN"),
]

TRAIN_END = "2021-01-01"
VALIDATION_END = "2022-01-01"


def make_cleaned_frame(rows=6000, seed=7):
    generator = np.random.default_rng(seed)
    start = pd.Timestamp("2016-01-14 20:00:00")
    end = pd.Timestamp("2023-03-31 23:00:00")
    seconds = generator.integers(0, int((end - start).total_seconds()), size=rows)
    start_times = pd.Series(start + pd.to_timedelta(seconds, unit="s")).sort_values().reset_index(drop=True)
    years = start_times.dt.year.to_numpy()
    sources = np.where(generator.random(rows) < 0.55, "Source1", np.where(generator.random(rows) < 0.9, "Source2", "Source3"))
    severity = np.full(rows, 2)
    draw = generator.random(rows)
    severity = np.where((sources == "Source1") & (draw < 0.1), 4, severity)
    severity = np.where((sources != "Source1") & (draw < 0.35), 3, severity)
    severity = np.where((draw > 0.985) & np.isin(years, [2020, 2022]), 1, severity)
    states = generator.choice(["CA", "TX", "FL", "NY"], size=rows)
    counties = np.array([f"{state}_County_{number}" for state, number in zip(states, generator.integers(0, 5, size=rows))], dtype=object)
    cities = np.array([f"{state}_City_{number}" for state, number in zip(states, generator.integers(0, 8, size=rows))], dtype=object)
    hour = start_times.dt.hour.to_numpy()
    weekday = start_times.dt.day_of_week.to_numpy()
    month = start_times.dt.month.to_numpy()
    temperature = generator.normal(60, 15, size=rows)
    temperature_missing = generator.random(rows) < 0.03
    temperature = np.where(temperature_missing, np.nan, temperature)
    frame = {}
    for name, column_type in OUTPUT_SCHEMA:
        if column_type == "VARCHAR":
            frame[name] = np.full(rows, "text", dtype=object)
        elif column_type == "BOOLEAN":
            frame[name] = generator.random(rows) < 0.2
        elif column_type == "DOUBLE":
            frame[name] = generator.normal(10, 3, size=rows)
        elif column_type == "TIMESTAMP":
            frame[name] = start_times
        else:
            frame[name] = np.zeros(rows, dtype=int)
    frame["ID"] = np.array([f"A-{number}" for number in range(rows)], dtype=object)
    frame["Source"] = sources.astype(object)
    frame["Severity"] = severity
    frame["Start_Time"] = start_times
    frame["End_Time"] = start_times + pd.Timedelta(minutes=45)
    frame["Year"] = years
    frame["Month"] = month
    frame["Hour"] = hour
    frame["DayOfWeek"] = weekday
    frame["IsWeekend"] = weekday >= 5
    frame["Hour_Sin"] = np.sin(2 * np.pi * hour / 24)
    frame["Hour_Cos"] = np.cos(2 * np.pi * hour / 24)
    frame["State"] = states.astype(object)
    frame["County"] = counties
    frame["City"] = cities
    frame["Timezone"] = np.where(np.isin(states, ["CA"]), "US/Pacific", "US/Eastern").astype(object)
    frame["Weather_Bucket"] = generator.choice(["Clear", "Cloudy", "Rain"], size=rows).astype(object)
    frame["Wind_Dir_Bucket"] = generator.choice(["North", "South", "Calm"], size=rows).astype(object)
    frame["Time_Of_Day"] = np.where(hour < 12, "Morning", "Afternoon").astype(object)
    frame["Sunrise_Sunset"] = np.where((hour >= 6) & (hour < 18), "Day", "Night").astype(object)
    frame["Civil_Twilight"] = frame["Sunrise_Sunset"]
    frame["Temperature(F)"] = temperature
    frame["Temperature_Missing"] = temperature_missing
    frame["Turning_Loop"] = np.zeros(rows, dtype=bool)
    frame["Flag_End_Before_Start"] = np.zeros(rows, dtype=bool)
    frame["Flag_Duplicate_ID_Conflict"] = np.zeros(rows, dtype=bool)
    frame["Flag_Same_Event_Other_ID"] = generator.random(rows) < 0.05
    frame["End_Coordinates_Missing"] = sources != "Source1"
    frame["Distance(mi)"] = np.where(sources == "Source1", 0.4, 0.0)
    frame["Duration_min"] = np.full(rows, 45.0)
    return pd.DataFrame(frame)[[name for name, _ in OUTPUT_SCHEMA]]


@pytest.fixture(scope="module")
def cleaned_path(tmp_path_factory):
    directory = tmp_path_factory.mktemp("cleaned")
    path = directory / "us_accidents_clean.parquet"
    make_cleaned_frame().to_parquet(path, index=False)
    return path


@pytest.fixture(scope="module")
def built(tmp_path_factory, cleaned_path):
    directory = tmp_path_factory.mktemp("built")
    output_path = directory / "ml_dataset.parquet"
    connection = dataset.connect()
    dataset.build_ml_dataset(connection, cleaned_path, output_path, TRAIN_END, VALIDATION_END)
    dataset.register_dataset_view(connection, output_path)
    yield connection, output_path
    connection.close()


def test_catalog_covers_exactly_the_cleaned_columns():
    expected = [name for name, _ in OUTPUT_SCHEMA]
    assert policy.catalog_columns() == expected
    assert len(set(expected)) == len(expected) == 82


def test_every_catalog_entry_has_valid_role_and_reason():
    roles = {policy.ROLE_TARGET, policy.ROLE_METADATA, policy.ROLE_FEATURE, policy.ROLE_DERIVED_SOURCE, policy.ROLE_EXCLUDED}
    for entry in policy.all_entries():
        assert entry.role in roles
        assert entry.reason.strip()
        if entry.role == policy.ROLE_FEATURE:
            assert entry.kind != policy.KIND_NONE


def test_feature_sets_contain_no_leaking_columns():
    for name in policy.FEATURE_SET_GROUPS:
        policy.feature_columns(name)
        leakage.require_no_leakage(policy.feature_columns(name))


def test_source_ablation_requires_explicit_permission():
    columns = policy.feature_columns(policy.SOURCE_ABLATION_SET)
    assert policy.SOURCE_COLUMN in columns
    with pytest.raises(ValueError):
        leakage.require_no_leakage(columns)
    leakage.require_no_leakage(columns, allow_source=True)


@pytest.mark.parametrize(
    "column",
    [
        "End_Time",
        "Duration_min",
        "Severity",
        "target_Severity",
        "Distance(mi)",
        "End_Coordinates_Missing",
        "End_Lat",
        "Flag_Same_Event_Other_ID",
        "meta_Source",
        "ID",
        "Year",
        "City",
        "Severity_Label",
        "End_Anything",
    ],
)
def test_leakage_guard_blocks_forbidden_columns(column):
    assert leakage.find_leaking_columns([column]) == [column]


def test_core_features_are_the_documented_report_time_context():
    core = policy.feature_columns("core")
    for required in ["Hour_Sin", "Start_Lat", "State", "Temperature(F)", "Weather_Bucket", "Junction", "Sunrise_Sunset"]:
        assert required in core
    for forbidden in ["Source", "Year", "Distance(mi)", "Duration_min", "End_Lat", "Turning_Loop"]:
        assert forbidden not in core


def test_unknown_feature_set_is_rejected():
    with pytest.raises(ValueError):
        policy.feature_columns("everything")


def test_cutoff_validation():
    assert dataset.validate_cutoffs("2021-01-01", "2022-01-01") == ("2021-01-01", "2022-01-01")
    with pytest.raises(ValueError):
        dataset.validate_cutoffs("2022-01-01", "2021-01-01")
    with pytest.raises(ValueError):
        dataset.validate_cutoffs("2021-01-01", "2021-01-01")
    with pytest.raises(ValueError):
        dataset.validate_cutoffs("01/01/2021", "2022-01-01")


def test_dataset_has_policy_columns_and_all_rows(built, cleaned_path):
    connection, output_path = built
    columns = dataset.read_input_columns(connection, output_path)
    assert columns == policy.dataset_columns()
    assert connection.execute("SELECT count(*) FROM ml").fetchone()[0] == len(pd.read_parquet(cleaned_path))


def test_dataset_feature_columns_carry_no_leakage(built):
    connection, output_path = built
    columns = dataset.read_input_columns(connection, output_path)
    features = [name for name in columns if not name.startswith(policy.METADATA_PREFIX) and name != policy.TARGET_COLUMN]
    assert leakage.find_leaking_columns(features) == []


def test_split_is_chronological_and_follows_cutoffs(built):
    connection, _ = built
    bounds = validation.split_bounds(connection)
    assert bounds["train"]["last_start"] < pd.Timestamp(TRAIN_END)
    assert bounds["validation"]["first_start"] >= pd.Timestamp(TRAIN_END)
    assert bounds["validation"]["last_start"] < pd.Timestamp(VALIDATION_END)
    assert bounds["test"]["first_start"] >= pd.Timestamp(VALIDATION_END)


def test_dataset_is_sorted_by_start_time(built):
    connection, _ = built
    start_times = connection.execute(f"SELECT {policy.START_TIME_COLUMN} FROM ml").df()[policy.START_TIME_COLUMN]
    assert start_times.is_monotonic_increasing


def test_geo_keys_join_state_and_name(built):
    connection, _ = built
    frame = connection.execute("SELECT State, State_County, State_City FROM ml LIMIT 50").df()
    for record in frame.to_dict("records"):
        assert record["State_County"].startswith(record["State"] + "|")
        assert record["State_City"].startswith(record["State"] + "|")


def test_geo_key_is_null_when_a_part_is_missing(tmp_path):
    frame = make_cleaned_frame(rows=400)
    frame.loc[0:9, "County"] = None
    input_path = tmp_path / "input.parquet"
    frame.to_parquet(input_path, index=False)
    connection = dataset.connect()
    output_path = tmp_path / "out.parquet"
    dataset.build_ml_dataset(connection, input_path, output_path, TRAIN_END, VALIDATION_END)
    dataset.register_dataset_view(connection, output_path)
    nulls = connection.execute("SELECT count(*) FROM ml WHERE State_County IS NULL").fetchone()[0]
    assert nulls == 10


def test_missing_values_stay_null_in_the_dataset(built, cleaned_path):
    connection, _ = built
    expected = int(pd.read_parquet(cleaned_path)["Temperature(F)"].isna().sum())
    observed = connection.execute('SELECT count(*) FROM ml WHERE "Temperature(F)" IS NULL').fetchone()[0]
    assert observed == expected and expected > 0


def test_coverage_tables_account_for_every_record(built):
    connection, _ = built
    tables = coverage.build_coverage_tables(connection, (TRAIN_END, VALIDATION_END))
    total = connection.execute("SELECT count(*) FROM ml").fetchone()[0]
    assert tables["split_summary"]["records"].sum() == total
    assert tables["class_by_split_source"]["records"].sum() == total
    assert tables["class_by_split_year"]["records"].sum() == total
    assert tables["monthly_severity_counts"]["records"].sum() == total
    summary = tables["split_summary"]
    for value in coverage.CLASS_VALUES:
        assert summary[f"severity_{value}"].sum() == connection.execute(f"SELECT count(*) FROM ml WHERE target_Severity = {value}").fetchone()[0]


def test_candidate_cutoffs_include_the_selected_pair_once(built):
    connection, _ = built
    monthly = coverage.monthly_severity_counts(connection)
    table = coverage.candidate_cutoff_table(monthly, (TRAIN_END, VALIDATION_END))
    selected = table[table["selected"]]
    assert len(selected) == 3
    assert set(selected["split"]) == {"train", "validation", "test"}
    custom = coverage.candidate_cutoff_table(monthly, ("2020-03-01", "2021-03-01"))
    assert custom["selected"].sum() == 3
    per_pair = custom.groupby(["train_end", "validation_end"])["records"].sum()
    assert (per_pair == monthly["records"].sum()).all()


def test_unseen_categories_detects_test_only_value(tmp_path):
    frame = make_cleaned_frame(rows=1200)
    test_rows = frame["Start_Time"] >= pd.Timestamp(VALIDATION_END)
    frame.loc[test_rows, "State"] = "ZZ"
    input_path = tmp_path / "input.parquet"
    frame.to_parquet(input_path, index=False)
    connection = dataset.connect()
    output_path = tmp_path / "out.parquet"
    dataset.build_ml_dataset(connection, input_path, output_path, TRAIN_END, VALIDATION_END)
    dataset.register_dataset_view(connection, output_path)
    unseen = coverage.unseen_categories(connection)
    row = unseen[(unseen["feature"] == "State") & (unseen["split"] == "test")].iloc[0]
    assert row["unseen_row_pct"] == 100.0
    assert row["unseen_categories"] == 1
    check = validation.check_unseen_categories(unseen)
    assert check["status"] == "warn"


def test_validation_checks_pass_on_a_correct_build(built, cleaned_path):
    connection, output_path = built
    tables = coverage.build_coverage_tables(connection, (TRAIN_END, VALIDATION_END))
    columns = dataset.read_input_columns(connection, output_path)
    checks = validation.run_checks(connection, cleaned_path, columns, tables, TRAIN_END, VALIDATION_END, [])
    failed = [check for check in checks if check["status"] == "fail"]
    assert failed == []
    names = {check["check"] for check in checks}
    assert {"row_count_matches_input", "ids_unique_across_splits", "feature_columns_free_of_leakage", "split_order_strict"} <= names


def test_validation_detects_duplicate_ids_and_wrong_cutoffs(built, cleaned_path, tmp_path):
    connection, output_path = built
    frame = pd.read_parquet(output_path)
    frame.loc[1, policy.ID_COLUMN] = frame.loc[0, policy.ID_COLUMN]
    tampered_path = tmp_path / "tampered.parquet"
    frame.to_parquet(tampered_path, index=False)
    other = duckdb.connect()
    dataset.register_dataset_view(other, tampered_path)
    tables = coverage.build_coverage_tables(other, (TRAIN_END, VALIDATION_END))
    columns = dataset.read_input_columns(other, tampered_path)
    checks = {check["check"]: check for check in validation.run_checks(other, cleaned_path, columns, tables, "2019-01-01", "2020-01-01", [])}
    assert checks["ids_unique_across_splits"]["status"] == "fail"
    assert checks["split_matches_cutoffs"]["status"] == "fail"


def test_validation_detects_leaking_column_in_dataset():
    columns = policy.dataset_columns() + ["Duration_min"]
    assert validation.check_dataset_columns(columns)["status"] == "fail"
    assert validation.check_no_leakage(columns)["status"] == "fail"


def test_class_source_dependence_warns_when_one_source_owns_a_class():
    frame = pd.DataFrame(
        {
            "split": ["test", "test"],
            "source": ["Source1", "Source2"],
            "records": [100, 100],
            "severity_1": [0, 0],
            "severity_2": [50, 50],
            "severity_3": [0, 50],
            "severity_4": [50, 0],
        }
    )
    checks = {check["check"]: check for check in validation.check_class_source_dependence(frame)}
    assert checks["class_source_dependence_test"]["status"] == "warn"
    assert "class 3" in checks["class_source_dependence_test"]["observed"]
    assert checks["class_source_dependence_train"]["status"] == "pass"


def test_class_minimum_warning_for_sparse_classes(built):
    connection, _ = built
    tables = coverage.build_coverage_tables(connection, (TRAIN_END, VALIDATION_END))
    checks = validation.check_class_minimums(tables["split_summary"])
    assert {check["check"] for check in checks} == {"class_support_train", "class_support_validation", "class_support_test"}
    assert all(check["status"] == "warn" for check in checks)


def test_cramers_v_is_zero_for_independence_and_high_for_dependence():
    independent = np.array([[100, 100], [100, 100]])
    dependent = np.array([[200, 0], [0, 200]])
    assert association.cramers_v_corrected(independent) == pytest.approx(0.0, abs=1e-9)
    assert association.cramers_v_corrected(dependent) > 0.95
    assert association.cramers_v_corrected(np.array([[5, 5]])) == 0.0


def test_eta_squared_is_one_for_group_determined_values_and_zero_for_equal_means():
    determined = pd.DataFrame({"n": [10, 10], "total": [10.0, 30.0], "total_sq": [10.0, 90.0]})
    equal_means = pd.DataFrame({"n": [10, 10], "total": [20.0, 20.0], "total_sq": [60.0, 40.0]})
    assert association.eta_squared(determined) == pytest.approx(1.0)
    assert association.eta_squared(equal_means) == pytest.approx(0.0, abs=1e-9)


def test_proxy_screen_flags_a_feature_built_from_source(tmp_path):
    frame = make_cleaned_frame(rows=3000)
    frame["Weather_Bucket"] = np.where(frame["Source"] == "Source1", "Clear", "Rain")
    input_path = tmp_path / "input.parquet"
    frame.to_parquet(input_path, index=False)
    connection = dataset.connect()
    output_path = tmp_path / "out.parquet"
    dataset.build_ml_dataset(connection, input_path, output_path, TRAIN_END, VALIDATION_END)
    dataset.register_dataset_view(connection, output_path)
    screen = association.source_proxy_screen(connection)
    row = screen[screen["feature"] == "Weather_Bucket"].iloc[0]
    assert row["vs_source"] > 0.9
    assert "source_proxy" in row["review_reasons"]
    hour = screen[screen["feature"] == "Hour_Sin"].iloc[0]
    assert hour["vs_source"] < 0.1
    assert list(screen.columns) == association.SCREEN_COLUMNS
    assert len(screen) == len(policy.entries_for("full_candidate"))


def test_memory_limit_reads_argument_then_environment(monkeypatch):
    monkeypatch.delenv(settings.MEMORY_LIMIT_VARIABLE, raising=False)
    assert settings.read_memory_limit_gib() is None
    monkeypatch.setenv(settings.MEMORY_LIMIT_VARIABLE, "12")
    assert settings.read_memory_limit_gib() == 12
    assert settings.read_memory_limit_gib(8) == 8
    with pytest.raises(ValueError):
        settings.read_memory_limit_gib(0)


def test_connect_applies_memory_limit(tmp_path):
    connection = dataset.connect(memory_limit_gib=2, temp_directory=tmp_path / "tmp")
    limit = connection.execute("SELECT current_setting('memory_limit')").fetchone()[0]
    assert "GiB" in limit
    connection.close()


def test_markdown_table_handles_empty_and_pipes():
    assert markdown_table(pd.DataFrame()) == "_No rows._"
    text = markdown_table(pd.DataFrame({"a": ["x|y"], "b": [1.5]}))
    assert "x/y" in text and "1.5" in text


def test_command_reports_missing_cleaned_parquet(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv(settings.MEMORY_LIMIT_VARIABLE, raising=False)
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    code = main(["--project-root", str(tmp_path)])
    message = capsys.readouterr().err
    assert code == 2
    assert "python -m us_accidents.cli clean" in message


def test_command_rejects_bad_cutoffs(tmp_path, capsys):
    code = main(["--project-root", str(tmp_path), "--train-end", "2022-01-01", "--validation-end", "2021-01-01"])
    assert code == 2
    assert "earlier" in capsys.readouterr().err


def test_command_end_to_end_writes_dataset_and_reports(tmp_path, monkeypatch):
    monkeypatch.delenv(settings.MEMORY_LIMIT_VARIABLE, raising=False)
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    processed = tmp_path / "data" / "processed"
    processed.mkdir(parents=True)
    make_cleaned_frame(rows=2500).to_parquet(processed / "us_accidents_clean.parquet", index=False)
    code = main(["--project-root", str(tmp_path), "--memory-limit-gib", "2"])
    assert code == 0
    report_directory = tmp_path / "reports" / "ml_dataset"
    assert (tmp_path / "data" / "processed" / "ml" / "ml_dataset.parquet").is_file()
    assert not list((tmp_path / "data" / "processed" / "ml").glob("*.partial"))
    summary = json.loads((report_directory / "ml_dataset_summary.json").read_text(encoding="utf-8"))
    assert summary["status_counts"]["fail"] == 0
    assert summary["records"] == 2500
    assert summary["feature_sets"]["core"] == policy.feature_columns("core")
    assert "Source" not in summary["feature_sets"]["full_candidate"]
    for name in ["ml_dataset_report.md", "validation_checks.csv", "feature_policy.csv"]:
        assert (report_directory / name).is_file()
    for name in ["split_summary", "class_by_split_source", "candidate_cutoffs", "source_proxy_screen", "unseen_categories", "feature_summary_by_split"]:
        assert (report_directory / "tables" / f"{name}.csv").is_file()
    report_text = (report_directory / "ml_dataset_report.md").read_text(encoding="utf-8")
    assert str(tmp_path) not in report_text
    assert "Split summary" in report_text


def test_command_skip_screen_omits_proxy_table(tmp_path, monkeypatch):
    monkeypatch.delenv(settings.MEMORY_LIMIT_VARIABLE, raising=False)
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    processed = tmp_path / "data" / "processed"
    processed.mkdir(parents=True)
    make_cleaned_frame(rows=1500).to_parquet(processed / "us_accidents_clean.parquet", index=False)
    assert main(["--project-root", str(tmp_path), "--skip-screen"]) == 0
    assert not (tmp_path / "reports" / "ml_dataset" / "tables" / "source_proxy_screen.csv").exists()


def test_command_fails_when_required_columns_are_missing(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv(settings.MEMORY_LIMIT_VARIABLE, raising=False)
    (tmp_path / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    processed = tmp_path / "data" / "processed"
    processed.mkdir(parents=True)
    make_cleaned_frame(rows=300).drop(columns=["Weather_Bucket"]).to_parquet(processed / "us_accidents_clean.parquet", index=False)
    assert main(["--project-root", str(tmp_path)]) == 2
    assert "Weather_Bucket" in capsys.readouterr().err


def test_uncataloged_input_columns_are_reported_and_not_used(tmp_path):
    frame = make_cleaned_frame(rows=500)
    frame["Brand_New_Column"] = 1
    input_path = tmp_path / "input.parquet"
    frame.to_parquet(input_path, index=False)
    connection = dataset.connect()
    columns = dataset.read_input_columns(connection, input_path)
    assert dataset.find_uncataloged_columns(columns) == ["Brand_New_Column"]
    output_path = tmp_path / "out.parquet"
    dataset.build_ml_dataset(connection, input_path, output_path, TRAIN_END, VALIDATION_END)
    assert "Brand_New_Column" not in dataset.read_input_columns(connection, output_path)


def test_ml_source_files_contain_no_comments_or_docstrings():
    package_directory = Path(dataset.__file__).parent
    for path in package_directory.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        assert not [token for token in tokens if token.type == tokenize.COMMENT], path.name
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                assert ast.get_docstring(node) is None, path.name
