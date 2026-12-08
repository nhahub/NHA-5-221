import duckdb

from us_accidents.cleaning import expressions, rules
from us_accidents.cleaning.stages import fetch_dicts
from us_accidents.data.profiling import SENTINEL_SQL, quote_identifier
from us_accidents.data.sources import sql_path

TEXT_OUTPUT_COLUMNS = (
    "ID",
    "Source",
    "Street",
    "City",
    "County",
    "State",
    "Zipcode",
    "Country",
    "Timezone",
    "Airport_Code",
    "Weather_Condition",
    "Wind_Direction",
    "Sunrise_Sunset",
    "Civil_Twilight",
    "Nautical_Twilight",
    "Astronomical_Twilight",
)

PLACEHOLDER_OUTPUT_COLUMNS = (
    "State",
    "Zipcode",
    "Country",
    "Timezone",
    "Airport_Code",
    "Weather_Condition",
    "Wind_Direction",
    "Sunrise_Sunset",
    "Civil_Twilight",
    "Nautical_Twilight",
    "Astronomical_Twilight",
)

CALENDAR_MISMATCH_SQL = (
    "SELECT count(*) FROM cleaned_output WHERE "
    "Year <> CAST(strftime(Start_Time, '%Y') AS INTEGER) "
    "OR Month <> CAST(strftime(Start_Time, '%m') AS INTEGER) "
    "OR Day <> CAST(strftime(Start_Time, '%d') AS INTEGER) "
    "OR Hour <> CAST(strftime(Start_Time, '%H') AS INTEGER) "
    "OR DayOfWeek <> ((CAST(strftime(Start_Time, '%w') AS INTEGER) + 6) % 7) "
    "OR IsWeekend <> (DayOfWeek >= 5) "
    "OR Quarter <> (((Month - 1) // 3) + 1) "
    "OR Month_Name <> strftime(Start_Time, '%B') "
    "OR Day_Name <> strftime(Start_Time, '%A')"
)

TIME_OF_DAY_MISMATCH_SQL = (
    "SELECT count(*) FROM cleaned_output WHERE Time_Of_Day IS NULL OR Time_Of_Day <> CASE "
    "WHEN Hour < 6 THEN 'Night' WHEN Hour < 12 THEN 'Morning' WHEN Hour < 18 THEN 'Afternoon' ELSE 'Evening' END"
)

DURATION_MISMATCH_SQL = (
    "SELECT count(*) FROM cleaned_output WHERE "
    "(Duration_min IS NOT NULL AND (End_Time IS NULL OR End_Time < Start_Time "
    "OR abs(Duration_min - round((epoch(End_Time) - epoch(Start_Time)) / 60.0, 2)) > 0.0001)) "
    "OR (Duration_min IS NULL AND End_Time IS NOT NULL AND End_Time >= Start_Time)"
)

CYCLICAL_MISMATCH_SQL = (
    "SELECT count(*) FROM cleaned_output WHERE "
    "abs(Hour_Sin * Hour_Sin + Hour_Cos * Hour_Cos - 1) > 1e-9 "
    "OR abs(DayOfWeek_Sin * DayOfWeek_Sin + DayOfWeek_Cos * DayOfWeek_Cos - 1) > 1e-9 "
    "OR abs(Month_Sin * Month_Sin + Month_Cos * Month_Cos - 1) > 1e-9"
)


def road_count_sql() -> str:
    known = " + ".join(f"CASE WHEN {quote_identifier(name)} THEN 1 ELSE 0 END" for name in rules.BOOLEAN_COLUMNS)
    unknown = " + ".join(f"CASE WHEN {quote_identifier(name)} IS NULL THEN 1 ELSE 0 END" for name in rules.BOOLEAN_COLUMNS)
    return (
        "SELECT count(*) FROM cleaned_output WHERE "
        f"Road_Feature_Count <> ({known}) OR Road_Feature_Unknown_Count <> ({unknown})"
    )


def bounds_violation_sql() -> str:
    parts = []
    for name, (lower, upper) in rules.HARD_BOUNDS.items():
        column = quote_identifier(name)
        if lower is not None:
            parts.append(f"{column} < {lower}")
        if upper is not None:
            parts.append(f"{column} > {upper}")
    return "SELECT count(*) FROM cleaned_output WHERE " + " OR ".join(parts)


def placeholder_remaining_sql() -> str:
    parts = [
        f"lower(trim({quote_identifier(name)})) IN ({expressions.placeholder_values_sql(name)})" for name in PLACEHOLDER_OUTPUT_COLUMNS
    ]
    return "SELECT count(*) FROM cleaned_output WHERE " + " OR ".join(parts)


def padded_text_sql() -> str:
    parts = []
    for name in TEXT_OUTPUT_COLUMNS:
        column = quote_identifier(name)
        parts.append(f"{column} <> trim({column}) OR {column} LIKE '%  %' OR {column} = ''")
    return "SELECT count(*) FROM cleaned_output WHERE " + " OR ".join(parts)


def quoted_list(values) -> str:
    return ", ".join(f"'{value}'" for value in values)


def validation_checks() -> list[tuple[str, str, int | None, str]]:
    normalized_codes = sorted(set(rules.WIND_NORMALIZATION.values()))
    bucket_values = sorted(set(rules.WIND_BUCKETS.values()) | {rules.UNAVAILABLE_BUCKET})
    return [
        ("severity_values_valid", "SELECT count(*) FROM cleaned_output WHERE Severity IS NULL OR Severity NOT IN (1, 2, 3, 4)", 0, "Severity must be 1-4 in every row"),
        ("start_time_within_window", f"SELECT count(*) FROM cleaned_output WHERE Start_Time < TIMESTAMP '{rules.WINDOW_START}' OR Start_Time >= TIMESTAMP '{rules.WINDOW_END_EXCLUSIVE}'", 0, "Start_Time inside 2016-2023"),
        ("start_coordinates_valid", "SELECT count(*) FROM cleaned_output WHERE Start_Lat IS NULL OR Start_Lng IS NULL OR Start_Lat NOT BETWEEN -90 AND 90 OR Start_Lng NOT BETWEEN -180 AND 180 OR (Start_Lat = 0 AND Start_Lng = 0)", 0, "Start coordinates valid"),
        ("end_coordinates_valid_or_null", "SELECT count(*) FROM cleaned_output WHERE (End_Lat IS NULL) <> (End_Lng IS NULL) OR End_Lat NOT BETWEEN -90 AND 90 OR End_Lng NOT BETWEEN -180 AND 180", 0, "End coordinates are a valid pair or both null"),
        ("calendar_features_match_start_time", CALENDAR_MISMATCH_SQL, 0, "Year, Month, Day, Hour, DayOfWeek, IsWeekend, Quarter and names recomputed independently"),
        ("time_of_day_matches_hour", TIME_OF_DAY_MISMATCH_SQL, 0, "Time_Of_Day bands"),
        ("cyclical_features_on_unit_circle", CYCLICAL_MISMATCH_SQL, 0, "sin^2 + cos^2 = 1"),
        ("duration_matches_timestamps", DURATION_MISMATCH_SQL, 0, "Duration_min equals the rounded End_Time - Start_Time difference and is null when End_Time is missing or before Start_Time"),
        ("road_feature_counts_match_booleans", road_count_sql(), 0, "Road_Feature_Count counts known True values; unknown count counts nulls"),
        ("numeric_hard_bounds_respected", bounds_violation_sql(), 0, "No value outside the hard bounds"),
        ("no_placeholder_text_left", placeholder_remaining_sql(), 0, "Unknown and sentinel text converted to null"),
        ("no_padded_or_blank_text", padded_text_sql(), 0, "No leading, trailing, repeated or empty text"),
        ("wind_direction_codes_valid", f"SELECT count(*) FROM cleaned_output WHERE Wind_Direction IS NOT NULL AND Wind_Direction NOT IN ({quoted_list(normalized_codes)})", 0, "Wind_Direction uses the 16-point compass plus VAR and CALM"),
        ("wind_bucket_values_valid", f"SELECT count(*) FROM cleaned_output WHERE Wind_Dir_Bucket IS NULL OR Wind_Dir_Bucket NOT IN ({quoted_list(bucket_values)})", 0, "Wind_Dir_Bucket categories"),
        ("wind_bucket_unavailable_only_when_missing", "SELECT count(*) FROM cleaned_output WHERE (Wind_Dir_Bucket = 'Unavailable') <> (Wind_Direction IS NULL)", 0, "Unavailable bucket equals missing direction"),
        ("weather_bucket_values_valid", f"SELECT count(*) FROM cleaned_output WHERE Weather_Bucket IS NULL OR Weather_Bucket NOT IN ({quoted_list(rules.WEATHER_BUCKETS)})", 0, "Weather_Bucket categories"),
        ("weather_bucket_unavailable_only_when_missing", "SELECT count(*) FROM cleaned_output WHERE (Weather_Bucket = 'Unavailable') <> (Weather_Condition IS NULL)", 0, "Unavailable bucket equals missing condition"),
        ("missing_flags_match_values", "SELECT count(*) FROM cleaned_output WHERE (Temperature_Missing <> (\"Temperature(F)\" IS NULL)) OR (Humidity_Missing <> (\"Humidity(%)\" IS NULL)) OR (Weather_Condition_Missing <> (Weather_Condition IS NULL))", 0, "Missingness indicators agree with the values"),
        ("weather_timestamp_flag_matches", "SELECT count(*) FROM cleaned_output WHERE Weather_Timestamp_Missing <> (Weather_Timestamp IS NULL) OR (Weather_Age_Min IS NULL) <> (Weather_Timestamp IS NULL)", 0, "Weather age exists exactly when Weather_Timestamp exists"),
        ("description_not_in_output", "SELECT count(*) FROM (DESCRIBE cleaned_output) WHERE column_name = 'Description'", 0, "Free-text Description is excluded from the processed file"),
    ]


def run_validation(connection: duckdb.DuckDBPyConnection, output_path, expected_rows: int) -> list[dict]:
    connection.execute(f"CREATE OR REPLACE VIEW cleaned_output AS SELECT * FROM read_parquet('{sql_path(output_path)}')")
    results: list[dict] = []
    observed_rows = connection.execute("SELECT count(*) FROM cleaned_output").fetchone()[0]
    results.append(
        {
            "check": "row_count_matches_accounting",
            "status": "pass" if observed_rows == expected_rows else "fail",
            "observed": observed_rows,
            "expected": expected_rows,
            "detail": "Parquet rows equal rows kept by the filters",
        }
    )
    for name, sql, expected, detail in validation_checks():
        observed = connection.execute(sql).fetchone()[0]
        results.append(
            {
                "check": name,
                "status": "pass" if observed == expected else "fail",
                "observed": observed,
                "expected": expected,
                "detail": detail,
            }
        )
    return results


def boolean_state_counts(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    rows = []
    for name in rules.BOOLEAN_COLUMNS:
        column = quote_identifier(name)
        rows.extend(
            fetch_dicts(
                connection,
                f"SELECT '{name}' AS column_name, count(*) FILTER (WHERE {column}) AS true_count, "
                f"count(*) FILTER (WHERE NOT {column}) AS false_count, "
                f"count(*) FILTER (WHERE {column} IS NULL) AS unknown_null_count FROM cleaned_output",
            )
        )
    return rows


def missing_after_cleaning(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    columns = [row[0] for row in connection.execute("DESCRIBE cleaned_output").fetchall()]
    total = connection.execute("SELECT count(*) FROM cleaned_output").fetchone()[0]
    select_items = [f"count(*) - count({quote_identifier(name)}) AS n{index}" for index, name in enumerate(columns)]
    values = connection.execute("SELECT " + ", ".join(select_items) + " FROM cleaned_output").fetchone()
    return [
        {
            "column": name,
            "null_count": count,
            "null_pct": round(100 * count / total, 4) if total else None,
        }
        for name, count in zip(columns, values)
    ]


def flag_counts(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    names = [
        "Flag_End_Before_Start",
        "Flag_Duplicate_ID_Conflict",
        "Flag_Same_Event_Other_ID",
        "End_Coordinates_Missing",
    ]
    total = connection.execute("SELECT count(*) FROM cleaned_output").fetchone()[0]
    rows = []
    for name in names:
        count = connection.execute(f"SELECT count(*) FILTER (WHERE {quote_identifier(name)}) FROM cleaned_output").fetchone()[0]
        rows.append({"flag": name, "records": count, "share_percent": round(100 * count / total, 4) if total else None})
    return rows


def weather_condition_mapping(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    return fetch_dicts(
        connection,
        "SELECT coalesce(Weather_Condition, '<missing>') AS weather_condition, Weather_Bucket AS weather_bucket, "
        "count(*) AS records FROM cleaned_output GROUP BY 1, 2 ORDER BY 3 DESC, 1",
    )


def output_schema(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    return fetch_dicts(connection, "SELECT column_name AS column, column_type AS type FROM (DESCRIBE cleaned_output)")


def weather_bucket_distribution(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    return fetch_dicts(
        connection,
        "SELECT Weather_Bucket AS weather_bucket, count(*) AS records, "
        "round(100.0 * count(*) / sum(count(*)) OVER (), 4) AS share_percent "
        "FROM cleaned_output GROUP BY 1 ORDER BY 2 DESC",
    )


def wind_bucket_distribution(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    return fetch_dicts(
        connection,
        "SELECT Wind_Dir_Bucket AS wind_bucket, count(*) AS records, "
        "round(100.0 * count(*) / sum(count(*)) OVER (), 4) AS share_percent "
        "FROM cleaned_output GROUP BY 1 ORDER BY 2 DESC",
    )
