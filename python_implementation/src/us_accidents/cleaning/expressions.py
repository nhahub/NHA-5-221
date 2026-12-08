from us_accidents.cleaning import rules
from us_accidents.data.profiling import SENTINEL_SQL, quote_identifier

WHITESPACE_PATTERN = r"\s+"
ZIP_PATTERN = r"^[0-9]{5}"
ZIP_PLUS_PATTERN = r"^[0-9]{5}-"


def raw_text(name: str, names: set[str]) -> str:
    if name in names:
        return f"CAST({quote_identifier(name)} AS VARCHAR)"
    return "CAST(NULL AS VARCHAR)"


def collapse_whitespace(text: str) -> str:
    return f"regexp_replace(trim({text}), '{WHITESPACE_PATTERN}', ' ', 'g')"


def trimmed_text(name: str, names: set[str]) -> str:
    return f"nullif({collapse_whitespace(raw_text(name, names))}, '')"


def placeholder_values_sql(name: str) -> str:
    extras = "".join(f", '{value}'" for value in rules.EXTRA_PLACEHOLDERS.get(name, ()))
    return f"'unknown', {SENTINEL_SQL}{extras}"


def placeholder_condition(text: str, name: str) -> str:
    return f"({text} IS NULL OR trim({text}) = '' OR lower(trim({text})) IN ({placeholder_values_sql(name)}))"


def placeholder_text(name: str, names: set[str]) -> str:
    text = raw_text(name, names)
    expression = f"CASE WHEN {placeholder_condition(text, name)} THEN NULL ELSE {collapse_whitespace(text)} END"
    if name in rules.UPPERCASE_COLUMNS:
        return f"upper({expression})"
    return expression


def lighting_value(name: str, names: set[str]) -> str:
    cleaned = collapse_whitespace(raw_text(name, names))
    return f"CASE lower({cleaned}) WHEN 'day' THEN 'Day' WHEN 'night' THEN 'Night' END"


def zipcode_value(names: set[str]) -> str:
    text = f"trim({raw_text(rules.ZIPCODE_COLUMN, names)})"
    return f"CASE WHEN regexp_matches({text}, '{ZIP_PATTERN}') THEN substr({text}, 1, 5) END"


def parsed_number(name: str, names: set[str]) -> str:
    parsed = f"TRY_CAST({raw_text(name, names)} AS DOUBLE)"
    return f"CASE WHEN isnan({parsed}) THEN NULL ELSE {parsed} END"


def bounds_condition(parsed: str, name: str) -> str:
    lower, upper = rules.HARD_BOUNDS[name]
    parts = []
    if lower is not None:
        parts.append(f"{parsed} < {lower}")
    if upper is not None:
        parts.append(f"{parsed} > {upper}")
    return "(" + " OR ".join(parts) + ")"


def bounded_number(name: str, names: set[str]) -> str:
    parsed = parsed_number(name, names)
    return f"CASE WHEN {bounds_condition(parsed, name)} THEN NULL ELSE {parsed} END"


def parsed_timestamp(name: str, names: set[str]) -> str:
    return f"TRY_CAST(substr({raw_text(name, names)}, 1, 19) AS TIMESTAMP)"


def parsed_boolean(name: str, names: set[str]) -> str:
    text = f"lower(trim({raw_text(name, names)}))"
    return f"CASE {text} WHEN 'true' THEN TRUE WHEN 'false' THEN FALSE END"


def severity_value(names: set[str]) -> str:
    parsed = f"TRY_CAST({raw_text('Severity', names)} AS DOUBLE)"
    return f"CASE WHEN {parsed} IN (1, 2, 3, 4) THEN CAST({parsed} AS INTEGER) END"


def end_pair_valid(names: set[str]) -> str:
    latitude = parsed_number("End_Lat", names)
    longitude = parsed_number("End_Lng", names)
    return (
        f"({latitude} BETWEEN -90 AND 90 AND {longitude} BETWEEN -180 AND 180 "
        f"AND NOT ({latitude} = 0 AND {longitude} = 0))"
    )


def end_coordinate(name: str, names: set[str]) -> str:
    return f"CASE WHEN {end_pair_valid(names)} THEN {parsed_number(name, names)} END"


def wind_cleaned(names: set[str]) -> str:
    return placeholder_text(rules.WIND_DIRECTION_COLUMN, names)


def wind_normalization_sql(cleaned: str) -> str:
    branches = " ".join(f"WHEN '{raw}' THEN '{normalized}'" for raw, normalized in rules.WIND_NORMALIZATION.items())
    return f"CASE upper({cleaned}) {branches} END"


def wind_bucket_sql(normalized: str) -> str:
    branches = " ".join(f"WHEN '{code}' THEN '{bucket}'" for code, bucket in rules.WIND_BUCKETS.items())
    return f"CASE {normalized} {branches} ELSE '{rules.UNAVAILABLE_BUCKET}' END"


def weather_bucket_sql(condition: str) -> str:
    branches = []
    for bucket, terms in rules.WEATHER_BUCKET_RULES:
        tests = " OR ".join(f"lower({condition}) LIKE '%{term}%'" for term in terms)
        branches.append(f"WHEN {tests} THEN '{bucket}'")
    joined = " ".join(branches)
    return (
        f"CASE WHEN {condition} IS NULL THEN '{rules.UNAVAILABLE_BUCKET}' {joined} "
        f"ELSE '{rules.OTHER_BUCKET}' END"
    )


def time_of_day_sql(hour: str) -> str:
    branches = " ".join(f"WHEN {hour} BETWEEN {low} AND {high} THEN '{label}'" for label, low, high in rules.TIME_OF_DAY_BANDS)
    return f"CASE {branches} END"


def typed_select_items(names: set[str]) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = [("row_id", "row_number() OVER ()")]
    for name in ("ID", "Source", "Description", "Street", "City", "County"):
        items.append((name, trimmed_text(name, names)))
    items.append(("Severity", severity_value(names)))
    for name in rules.TIMESTAMP_COLUMNS:
        items.append((name, parsed_timestamp(name, names)))
    items.append(("Start_Lat", parsed_number("Start_Lat", names)))
    items.append(("Start_Lng", parsed_number("Start_Lng", names)))
    items.append(("End_Lat", end_coordinate("End_Lat", names)))
    items.append(("End_Lng", end_coordinate("End_Lng", names)))
    for name in rules.PLACEHOLDER_TEXT_COLUMNS:
        items.append((name, placeholder_text(name, names)))
    items.append((rules.ZIPCODE_COLUMN, zipcode_value(names)))
    items.append((rules.WIND_DIRECTION_COLUMN, wind_normalization_sql(wind_cleaned(names))))
    for name in rules.LIGHTING_COLUMNS:
        items.append((name, lighting_value(name, names)))
    for name in rules.NUMERIC_COLUMNS:
        items.append((name, bounded_number(name, names)))
    for name in rules.BOOLEAN_COLUMNS:
        items.append((name, parsed_boolean(name, names)))
    return items


def typed_table_sql(names: set[str]) -> str:
    select_list = ", ".join(f"{expression} AS {quote_identifier(alias)}" for alias, expression in typed_select_items(names))
    key_columns = ", ".join(quote_identifier(name) for name in ("Start_Time", "Start_Lat", "Start_Lng", "End_Time", "Description"))
    return f"CREATE TABLE typed AS SELECT *, hash({key_columns}) AS event_key FROM (SELECT {select_list} FROM source) AS base"


def correction_conditions(names: set[str]) -> list[tuple[str, str, str]]:
    conditions: list[tuple[str, str, str]] = []
    for name in rules.TRIM_ONLY_TEXT_COLUMNS + rules.PLACEHOLDER_TEXT_COLUMNS:
        text = raw_text(name, names)
        conditions.append((name, "whitespace_normalized", f"{text} IS NOT NULL AND trim({text}) <> '' AND {text} <> {collapse_whitespace(text)}"))
        conditions.append((name, "blank_to_null", f"{text} IS NOT NULL AND trim({text}) = ''"))
    for name in rules.PLACEHOLDER_TEXT_COLUMNS + (rules.WIND_DIRECTION_COLUMN,):
        text = raw_text(name, names)
        conditions.append(
            (name, "placeholder_to_null", f"{text} IS NOT NULL AND trim({text}) <> '' AND lower(trim({text})) IN ({placeholder_values_sql(name)})")
        )
    wind_text = raw_text(rules.WIND_DIRECTION_COLUMN, names)
    cleaned = wind_cleaned(names)
    normalized = wind_normalization_sql(cleaned)
    conditions.append((rules.WIND_DIRECTION_COLUMN, "blank_to_null", f"{wind_text} IS NOT NULL AND trim({wind_text}) = ''"))
    conditions.append((rules.WIND_DIRECTION_COLUMN, "alias_or_case_normalized", f"{normalized} IS NOT NULL AND {cleaned} <> {normalized}"))
    conditions.append((rules.WIND_DIRECTION_COLUMN, "unmapped_to_null", f"{cleaned} IS NOT NULL AND {normalized} IS NULL"))
    for name in rules.LIGHTING_COLUMNS:
        text = raw_text(name, names)
        conditions.append((name, "unrecognized_to_null", f"{text} IS NOT NULL AND {lighting_value(name, names)} IS NULL"))
    zip_text = f"trim({raw_text(rules.ZIPCODE_COLUMN, names)})"
    conditions.append((rules.ZIPCODE_COLUMN, "zip_plus4_truncated", f"regexp_matches({zip_text}, '{ZIP_PLUS_PATTERN}')"))
    conditions.append(
        (rules.ZIPCODE_COLUMN, "invalid_to_null", f"{zip_text} <> '' AND NOT regexp_matches({zip_text}, '{ZIP_PATTERN}')")
    )
    for name in rules.TIMESTAMP_COLUMNS:
        text = raw_text(name, names)
        conditions.append((name, "unparsable_to_null", f"{text} IS NOT NULL AND trim({text}) <> '' AND {parsed_timestamp(name, names)} IS NULL"))
    for name in ("Start_Lat", "Start_Lng", "End_Lat", "End_Lng") + rules.NUMERIC_COLUMNS:
        text = raw_text(name, names)
        conditions.append((name, "non_numeric_to_null", f"{text} IS NOT NULL AND trim({text}) <> '' AND {parsed_number(name, names)} IS NULL"))
    for name in rules.NUMERIC_COLUMNS:
        parsed = parsed_number(name, names)
        conditions.append((name, "out_of_bounds_to_null", f"{parsed} IS NOT NULL AND {bounds_condition(parsed, name)}"))
    end_latitude = parsed_number("End_Lat", names)
    end_longitude = parsed_number("End_Lng", names)
    conditions.append(
        (
            "End_Lat/End_Lng",
            "invalid_pair_to_null",
            f"({end_latitude} IS NOT NULL OR {end_longitude} IS NOT NULL) AND NOT {end_pair_valid(names)}",
        )
    )
    for name in rules.BOOLEAN_COLUMNS:
        text = raw_text(name, names)
        conditions.append((name, "unavailable_kept_as_null", f"{parsed_boolean(name, names)} IS NULL"))
        conditions.append(
            (name, "unparsable_text_to_null", f"{text} IS NOT NULL AND trim({text}) <> '' AND {parsed_boolean(name, names)} IS NULL")
        )
    return conditions


def output_select_items() -> list[tuple[str, str]]:
    hour = "date_part('hour', t.Start_Time)"
    weekday = "(date_part('isodow', t.Start_Time) - 1)"
    month = "date_part('month', t.Start_Time)"
    items: list[tuple[str, str]] = [
        ("ID", "t.ID"),
        ("Source", "t.Source"),
        ("Severity", "t.Severity"),
        ("Start_Time", "t.Start_Time"),
        ("End_Time", "t.End_Time"),
        ("Weather_Timestamp", "t.Weather_Timestamp"),
        ("Year", "CAST(date_part('year', t.Start_Time) AS SMALLINT)"),
        ("Month", f"CAST({month} AS SMALLINT)"),
        ("Month_Name", "monthname(t.Start_Time)"),
        ("Day", "CAST(date_part('day', t.Start_Time) AS SMALLINT)"),
        ("Hour", f"CAST({hour} AS SMALLINT)"),
        ("DayOfWeek", f"CAST({weekday} AS SMALLINT)"),
        ("Day_Name", "dayname(t.Start_Time)"),
        ("IsWeekend", f"({weekday} >= 5)"),
        ("Quarter", "CAST(date_part('quarter', t.Start_Time) AS SMALLINT)"),
        ("Time_Of_Day", time_of_day_sql(hour)),
        ("Hour_Sin", f"sin(2 * pi() * {hour} / 24.0)"),
        ("Hour_Cos", f"cos(2 * pi() * {hour} / 24.0)"),
        ("DayOfWeek_Sin", f"sin(2 * pi() * {weekday} / 7.0)"),
        ("DayOfWeek_Cos", f"cos(2 * pi() * {weekday} / 7.0)"),
        ("Month_Sin", f"sin(2 * pi() * ({month} - 1) / 12.0)"),
        ("Month_Cos", f"cos(2 * pi() * ({month} - 1) / 12.0)"),
        ("Start_Lat", "t.Start_Lat"),
        ("Start_Lng", "t.Start_Lng"),
        ("End_Lat", "t.End_Lat"),
        ("End_Lng", "t.End_Lng"),
        ("Street", "t.Street"),
        ("City", "t.City"),
        ("County", "t.County"),
        ("State", "t.State"),
        ("Zipcode", "t.Zipcode"),
        ("Country", "t.Country"),
        ("Timezone", "t.Timezone"),
        ("Airport_Code", "t.Airport_Code"),
        ("Distance(mi)", 't."Distance(mi)"'),
        (
            "Duration_min",
            "CASE WHEN t.End_Time IS NOT NULL AND t.End_Time >= t.Start_Time "
            "THEN round(date_diff('second', t.Start_Time, t.End_Time) / 60.0, 2) END",
        ),
    ]
    for name in rules.WEATHER_NUMERIC_COLUMNS:
        items.append((name, f"t.{quote_identifier(name)}"))
    items.extend(
        [
            ("Wind_Direction", "t.Wind_Direction"),
            ("Wind_Dir_Bucket", wind_bucket_sql("t.Wind_Direction")),
            ("Weather_Condition", "t.Weather_Condition"),
            ("Weather_Bucket", weather_bucket_sql("t.Weather_Condition")),
            (
                "Weather_Age_Min",
                "CASE WHEN t.Weather_Timestamp IS NOT NULL "
                "THEN round(date_diff('second', t.Weather_Timestamp, t.Start_Time) / 60.0, 1) END",
            ),
        ]
    )
    for name in rules.BOOLEAN_COLUMNS:
        items.append((name, f"t.{quote_identifier(name)}"))
    known_sum = " + ".join(f"CAST(coalesce(t.{quote_identifier(name)}, FALSE) AS INTEGER)" for name in rules.BOOLEAN_COLUMNS)
    unknown_sum = " + ".join(f"CAST(t.{quote_identifier(name)} IS NULL AS INTEGER)" for name in rules.BOOLEAN_COLUMNS)
    items.append(("Road_Feature_Count", f"CAST({known_sum} AS SMALLINT)"))
    items.append(("Road_Feature_Unknown_Count", f"CAST({unknown_sum} AS SMALLINT)"))
    for name in rules.LIGHTING_COLUMNS:
        items.append((name, f"t.{name}"))
    for name in rules.MISSING_FLAG_COLUMNS:
        items.append((rules.missing_flag_name(name), f"t.{quote_identifier(name)} IS NULL"))
    items.append(("End_Coordinates_Missing", "(t.End_Lat IS NULL OR t.End_Lng IS NULL)"))
    items.append(("Flag_End_Before_Start", "(t.End_Time IS NOT NULL AND t.End_Time < t.Start_Time)"))
    items.append(("Flag_Duplicate_ID_Conflict", "(c.ID IS NOT NULL)"))
    items.append(("Flag_Same_Event_Other_ID", "(e.event_key IS NOT NULL)"))
    return items


def output_sql() -> str:
    select_list = ", ".join(f"{expression} AS {quote_identifier(alias)}" for alias, expression in output_select_items())
    return (
        f"SELECT {select_list} FROM typed t "
        f"JOIN row_decisions d ON d.row_id = t.row_id "
        f"LEFT JOIN conflicting_ids c ON c.ID = t.ID "
        f"LEFT JOIN same_event_keys e ON e.event_key = t.event_key "
        f"WHERE d.rejection_reason IS NULL"
    )
