import csv
import hashlib
import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from us_accidents.cleaning import expressions, rules
from us_accidents.cli import main


def configure_environment(monkeypatch, root: Path, raw_csv: Path | None) -> None:
    monkeypatch.setenv("US_ACCIDENTS_RAW_CSV", str(raw_csv) if raw_csv else "")
    monkeypatch.setenv("US_ACCIDENTS_CLEAN_PARQUET", "")
    monkeypatch.setenv("US_ACCIDENTS_INTERIM_DIR", str(root / "interim"))
    monkeypatch.setenv("US_ACCIDENTS_PROCESSED_DIR", str(root / "processed"))
    monkeypatch.setenv("US_ACCIDENTS_REPORTS_DIR", str(root / "reports"))


@pytest.fixture
def cleaned(tmp_path, monkeypatch, cleaning_csv):
    configure_environment(monkeypatch, tmp_path, cleaning_csv)
    exit_code = main(["clean", "--memory-limit-gib", "1", "--threads", "2"])
    frame = pd.read_parquet(tmp_path / "processed" / rules.OUTPUT_FILE_NAME)
    return {
        "exit_code": exit_code,
        "frame": frame.set_index("ID", drop=False),
        "report_dir": tmp_path / "reports" / "cleaning",
        "root": tmp_path,
    }


def read_csv_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_clean_command_succeeds_and_writes_outputs(cleaned):
    assert cleaned["exit_code"] == 0
    for name in (
        "cleaning_summary.json",
        "cleaning_report.md",
        "row_accounting.csv",
        "severity_before_after.csv",
        "value_corrections.csv",
        "feature_validation.csv",
        "missing_after_cleaning.csv",
        "boolean_state_counts.csv",
        "flag_counts.csv",
        "weather_condition_mapping.csv",
        "weather_bucket_distribution.csv",
        "wind_direction_mapping.csv",
        "wind_bucket_distribution.csv",
        "output_schema.csv",
    ):
        assert (cleaned["report_dir"] / name).is_file()


def test_all_validation_checks_pass(cleaned):
    rows = read_csv_rows(cleaned["report_dir"] / "feature_validation.csv")
    assert rows
    assert [row["check"] for row in rows if row["status"] != "pass"] == []


def test_row_accounting_counts_each_rejection_reason(cleaned):
    rows = {row["reason"]: row for row in read_csv_rows(cleaned["report_dir"] / "row_accounting.csv")}
    assert rows["invalid_severity"]["rows_removed"] == "1"
    assert rows["unparsable_start_time"]["rows_removed"] == "1"
    assert rows["start_time_outside_dataset_window"]["rows_removed"] == "1"
    assert rows["missing_start_coordinates"]["rows_removed"] == "1"
    assert rows["invalid_start_coordinates"]["rows_removed"] == "2"
    assert rows["start_coordinates_outside_united_states"]["rows_removed"] == "1"
    assert rows["exact_duplicate_row"]["rows_removed"] == "1"
    assert rows["exact_duplicate_row"]["rows_remaining"] == "32"
    assert len(cleaned["frame"]) == 32


def test_summary_reports_duplicate_handling(cleaned):
    summary = json.loads((cleaned["report_dir"] / "cleaning_summary.json").read_text(encoding="utf-8"))
    metadata = summary["metadata"]
    assert metadata["raw_rows"] == 40
    assert metadata["rows_kept"] == 32
    assert metadata["exact_duplicate_rows_found"] == 1
    assert metadata["conflicting_duplicate_id_values"] == 1
    assert metadata["same_event_keys_across_ids"] == 1
    assert summary["failed_checks"] == []


def test_conflicting_duplicate_id_is_kept_and_flagged(cleaned):
    frame = cleaned["frame"]
    rows = frame.loc[["A-1"]]
    assert len(rows) == 2
    assert rows["Flag_Duplicate_ID_Conflict"].all()
    assert set(rows["Severity"]) == {2, 3}


def test_same_event_under_different_ids_is_flagged_not_removed(cleaned):
    frame = cleaned["frame"]
    assert bool(frame.loc["A-2", "Flag_Same_Event_Other_ID"])
    assert bool(frame.loc["A-39", "Flag_Same_Event_Other_ID"])
    assert not bool(frame.loc["A-3", "Flag_Same_Event_Other_ID"])


def test_out_of_bounds_values_become_null_without_removing_rows(cleaned):
    frame = cleaned["frame"]
    assert pd.isna(frame.loc["A-3", "Humidity(%)"])
    assert bool(frame.loc["A-3", "Humidity_Missing"])
    assert pd.isna(frame.loc["A-4", "Wind_Speed(mph)"])
    assert frame.loc["A-5", "Humidity(%)"] == 50.0


def test_unknown_boolean_stays_null_and_is_not_false(cleaned):
    frame = cleaned["frame"]
    assert pd.isna(frame.loc["A-11", "Junction"])
    assert frame.loc["A-11", "Road_Feature_Unknown_Count"] == 1
    assert frame.loc["A-12", "Junction"] == True
    assert frame.loc["A-13", "Junction"] == False
    states = {row["column_name"]: row for row in read_csv_rows(cleaned["report_dir"] / "boolean_state_counts.csv")}
    assert states["Junction"]["unknown_null_count"] == "1"


def test_road_feature_count_counts_known_true_values(cleaned):
    frame = cleaned["frame"]
    assert frame.loc["A-12", "Road_Feature_Count"] == 1 + (1 if 12 % 4 == 0 else 0)
    assert frame.loc["A-11", "Road_Feature_Count"] == (1 if 11 % 4 == 0 else 0)


def test_wind_direction_is_normalized_and_bucketed(cleaned):
    frame = cleaned["frame"]
    assert frame.loc["A-6", "Wind_Direction"] == "N"
    assert frame.loc["A-6", "Wind_Dir_Bucket"] == "North"
    assert frame.loc["A-7", "Wind_Direction"] == "VAR"
    assert frame.loc["A-7", "Wind_Dir_Bucket"] == "Variable"
    assert frame.loc["A-8", "Wind_Dir_Bucket"] == "Calm"
    assert frame.loc["A-9", "Wind_Direction"] == "WNW"
    assert frame.loc["A-9", "Wind_Dir_Bucket"] == "West"
    assert pd.isna(frame.loc["A-10", "Wind_Direction"])
    assert frame.loc["A-10", "Wind_Dir_Bucket"] == "Unavailable"
    assert bool(frame.loc["A-10", "Wind_Direction_Missing"])


def test_weather_buckets_keep_unavailable_separate_from_other(cleaned):
    frame = cleaned["frame"]
    expected = {
        "A-5": "Unavailable",
        "A-16": "Ice and hail",
        "A-17": "Thunderstorm",
        "A-18": "Cloudy",
        "A-19": "Windy",
        "A-20": "Fog and haze",
        "A-21": "Other",
        "A-22": "Snow",
        "A-23": "Rain",
        "A-24": "Clear",
    }
    for identifier, bucket in expected.items():
        assert frame.loc[identifier, "Weather_Bucket"] == bucket
    assert pd.isna(frame.loc["A-5", "Weather_Condition"])


def test_na_precipitation_condition_is_unavailable_not_rain(cleaned):
    frame = cleaned["frame"]
    assert pd.isna(frame.loc["A-29", "Weather_Condition"])
    assert frame.loc["A-29", "Weather_Bucket"] == "Unavailable"
    assert bool(frame.loc["A-29", "Weather_Condition_Missing"])


def test_text_normalization_zipcode_and_state(cleaned):
    frame = cleaned["frame"]
    assert frame.loc["A-15", "City"] == "Los Angeles"
    assert frame.loc["A-12", "Zipcode"] == "90001"
    assert pd.isna(frame.loc["A-13", "Zipcode"])
    assert frame.loc["A-26", "State"] == "CA"
    assert frame.loc["A-26", "Sunrise_Sunset"] == "Night"
    assert pd.isna(frame.loc["A-26", "Civil_Twilight"])


def test_end_time_handling_and_duration(cleaned):
    frame = cleaned["frame"]
    assert bool(frame.loc["A-14", "Flag_End_Before_Start"])
    assert pd.isna(frame.loc["A-14", "Duration_min"])
    assert frame.loc["A-24", "Duration_min"] == 90.0
    assert not bool(frame.loc["A-24", "Flag_End_Before_Start"])


def test_invalid_end_coordinates_become_null(cleaned):
    frame = cleaned["frame"]
    assert pd.isna(frame.loc["A-25", "End_Lat"])
    assert pd.isna(frame.loc["A-25", "End_Lng"])
    assert bool(frame.loc["A-25", "End_Coordinates_Missing"])
    assert frame.loc["A-24", "End_Lat"] == pytest.approx(34.5 + 24 * 0.01)


def test_calendar_features_for_known_date(cleaned):
    row = cleaned["frame"].loc["A-24"]
    assert (row["Year"], row["Month"], row["Day"], row["Hour"]) == (2021, 7, 10, 8)
    assert row["Day_Name"] == "Saturday"
    assert row["DayOfWeek"] == 5
    assert bool(row["IsWeekend"])
    assert row["Quarter"] == 3
    assert row["Month_Name"] == "July"
    assert row["Time_Of_Day"] == "Morning"


def test_post_event_and_free_text_columns_are_present_or_excluded_as_documented(cleaned):
    columns = set(cleaned["frame"].columns)
    assert "Description" not in columns
    assert "Severity_Label" not in columns
    assert {"Duration_min", "End_Time", "Distance(mi)"} <= columns


def test_missing_indicator_for_blank_temperature(cleaned):
    frame = cleaned["frame"]
    assert bool(frame.loc["A-27", "Temperature_Missing"])
    assert not bool(frame.loc["A-24", "Temperature_Missing"])


def test_value_corrections_report_counts(cleaned):
    rows = read_csv_rows(cleaned["report_dir"] / "value_corrections.csv")
    lookup = {(row["column"], row["rule"]): int(row["records"]) for row in rows}
    assert lookup[("Weather_Condition", "placeholder_to_null")] == 2
    assert lookup[("Humidity(%)", "out_of_bounds_to_null")] == 1
    assert lookup[("Wind_Speed(mph)", "out_of_bounds_to_null")] == 1
    assert lookup[("Zipcode", "zip_plus4_truncated")] == 1
    assert lookup[("Junction", "unavailable_kept_as_null")] == 1
    assert lookup[("End_Lat/End_Lng", "invalid_pair_to_null")] == 1


def test_severity_before_after_lists_removed_rows(cleaned):
    rows = {row["severity"]: row for row in read_csv_rows(cleaned["report_dir"] / "severity_before_after.csv")}
    assert rows["invalid_or_missing"]["records_before"] == "1"
    assert rows["invalid_or_missing"]["records_after"] == "0"
    total_before = sum(int(row["records_before"]) for row in rows.values())
    total_after = sum(int(row["records_after"]) for row in rows.values())
    assert (total_before, total_after) == (40, 32)


def test_raw_csv_is_not_modified(tmp_path, monkeypatch, cleaning_csv):
    digest_before = hashlib.sha256(cleaning_csv.read_bytes()).hexdigest()
    configure_environment(monkeypatch, tmp_path, cleaning_csv)
    assert main(["clean", "--memory-limit-gib", "1"]) == 0
    assert hashlib.sha256(cleaning_csv.read_bytes()).hexdigest() == digest_before


def test_sample_mode_writes_to_sample_locations(tmp_path, monkeypatch, cleaning_csv):
    configure_environment(monkeypatch, tmp_path, cleaning_csv)
    assert main(["clean", "--sample-rows", "20", "--memory-limit-gib", "1"]) == 0
    assert (tmp_path / "processed" / "sample" / rules.SAMPLE_OUTPUT_FILE_NAME).is_file()
    assert (tmp_path / "reports" / "cleaning" / "sample" / "cleaning_summary.json").is_file()
    assert not (tmp_path / "processed" / rules.OUTPUT_FILE_NAME).exists()
    assert not list((tmp_path / "processed").rglob("*.tmp"))


def test_clean_is_repeatable(tmp_path, monkeypatch, cleaning_csv):
    configure_environment(monkeypatch, tmp_path, cleaning_csv)
    assert main(["clean", "--memory-limit-gib", "1"]) == 0
    first = pd.read_parquet(tmp_path / "processed" / rules.OUTPUT_FILE_NAME).sort_values(["ID", "Severity"]).reset_index(drop=True)
    assert main(["clean", "--memory-limit-gib", "1"]) == 0
    second = pd.read_parquet(tmp_path / "processed" / rules.OUTPUT_FILE_NAME).sort_values(["ID", "Severity"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(first, second)


def test_clean_fails_when_file_missing(tmp_path, monkeypatch):
    configure_environment(monkeypatch, tmp_path, tmp_path / "missing.csv")
    assert main(["clean"]) == 1


def test_clean_fails_when_not_configured(tmp_path, monkeypatch):
    configure_environment(monkeypatch, tmp_path, None)
    assert main(["clean"]) == 1


def test_clean_fails_when_required_column_is_absent(tmp_path, monkeypatch):
    path = tmp_path / "incomplete.csv"
    pd.DataFrame({"ID": ["A-1"], "Severity": ["2"]}).to_csv(path, index=False)
    configure_environment(monkeypatch, tmp_path, path)
    assert main(["clean", "--memory-limit-gib", "1"]) == 1


def evaluate(sql: str, values: list) -> list:
    connection = duckdb.connect(":memory:")
    connection.execute("CREATE TABLE samples (value VARCHAR)")
    for value in values:
        connection.execute("INSERT INTO samples VALUES (?)", [value])
    return [row[0] for row in connection.execute(f"SELECT {sql} FROM samples").fetchall()]


def test_wind_normalization_covers_every_alias():
    values = ["North", "south", "EAST", "west", "Var", "VARIABLE", "calm", "ssw", "Unknown", None]
    results = evaluate(expressions.wind_normalization_sql("value"), values)
    assert results == ["N", "S", "E", "W", "VAR", "VAR", "CALM", "SSW", None, None]


def test_every_compass_point_has_a_bucket():
    assert set(rules.COMPASS_POINTS) <= set(rules.WIND_BUCKETS)
    assert set(rules.WIND_NORMALIZATION.values()) == set(rules.WIND_BUCKETS)


def test_weather_bucket_rules_follow_priority_order():
    values = ["Light Rain with Thunder", "Snow and Sleet", "Mostly Cloudy / Windy", "Clear", "Volcanic Ash", None, "Blue Moon"]
    results = evaluate(expressions.weather_bucket_sql("value"), values)
    assert results == ["Thunderstorm", "Ice and hail", "Windy", "Clear", "Fog and haze", "Unavailable", "Other"]


def test_time_of_day_bands_cover_every_hour():
    connection = duckdb.connect(":memory:")
    rows = connection.execute(f"SELECT h, {expressions.time_of_day_sql('h')} FROM range(0, 24) t(h)").fetchall()
    assert all(label is not None for _, label in rows)
    assert {label for _, label in rows} == {"Night", "Morning", "Afternoon", "Evening"}


def test_missing_flag_name():
    assert rules.missing_flag_name("Temperature(F)") == "Temperature_Missing"
    assert rules.missing_flag_name("Weather_Condition") == "Weather_Condition_Missing"
