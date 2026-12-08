from us_accidents.cleaning.rules import BOOLEAN_COLUMNS, LIGHTING_COLUMNS, WEATHER_NUMERIC_COLUMNS

SEVERITY_VALUES = (1, 2, 3, 4)
VIEW_NAME = "accidents"

MISSING_FLAG_COLUMNS = (
    "Temperature_Missing",
    "Wind_Chill_Missing",
    "Humidity_Missing",
    "Pressure_Missing",
    "Visibility_Missing",
    "Wind_Speed_Missing",
    "Precipitation_Missing",
    "Weather_Condition_Missing",
    "Wind_Direction_Missing",
    "Sunrise_Sunset_Missing",
    "Weather_Timestamp_Missing",
    "End_Coordinates_Missing",
)

REQUIRED_COLUMNS = (
    "ID",
    "Source",
    "Severity",
    "Start_Time",
    "Year",
    "Month",
    "Month_Name",
    "Hour",
    "DayOfWeek",
    "Day_Name",
    "IsWeekend",
    "Quarter",
    "Time_Of_Day",
    "Start_Lat",
    "Start_Lng",
    "Street",
    "City",
    "County",
    "State",
    "Timezone",
    "Distance(mi)",
    "Duration_min",
    "Wind_Dir_Bucket",
    "Weather_Condition",
    "Weather_Bucket",
    "Road_Feature_Count",
    "Flag_End_Before_Start",
    "Flag_Same_Event_Other_ID",
    *WEATHER_NUMERIC_COLUMNS,
    *BOOLEAN_COLUMNS,
    *LIGHTING_COLUMNS,
    *MISSING_FLAG_COLUMNS,
)

HISTOGRAM_SPECS = (
    ("Temperature(F)", -20.0, 110.0, 5.0),
    ("Humidity(%)", 0.0, 100.0, 5.0),
    ("Pressure(in)", 24.0, 32.0, 0.25),
    ("Visibility(mi)", 0.0, 20.0, 1.0),
    ("Wind_Speed(mph)", 0.0, 60.0, 2.0),
    ("Precipitation(in)", 0.0, 2.0, 0.05),
)

WEATHER_BANDS = {
    "Temperature(F)": (
        ("below 32 F", None, 32),
        ("32 to 49 F", 32, 50),
        ("50 to 69 F", 50, 70),
        ("70 to 89 F", 70, 90),
        ("90 F and above", 90, None),
    ),
    "Humidity(%)": (
        ("below 40 %", None, 40),
        ("40 to 69 %", 40, 70),
        ("70 to 89 %", 70, 90),
        ("90 % and above", 90, None),
    ),
    "Visibility(mi)": (
        ("below 1 mi", None, 1),
        ("1 to 2.9 mi", 1, 3),
        ("3 to 6.9 mi", 3, 7),
        ("7 to 9.9 mi", 7, 10),
        ("10 mi and above", 10, None),
    ),
    "Wind_Speed(mph)": (
        ("below 5 mph", None, 5),
        ("5 to 9.9 mph", 5, 10),
        ("10 to 19.9 mph", 10, 20),
        ("20 mph and above", 20, None),
    ),
    "Precipitation(in)": (
        ("none recorded", None, 0.001),
        ("0.001 to 0.099 in", 0.001, 0.1),
        ("0.1 in and above", 0.1, None),
    ),
}

DURATION_BANDS = (
    ("under 15 min", None, 15),
    ("15 to 29 min", 15, 30),
    ("30 to 59 min", 30, 60),
    ("1 to 2 h", 60, 120),
    ("2 to 6 h", 120, 360),
    ("6 to 24 h", 360, 1440),
    ("1 to 7 days", 1440, 10080),
    ("over 7 days", 10080, None),
)

DISTANCE_BANDS = (
    ("zero", None, 0.0001),
    ("up to 0.5 mi", 0.0001, 0.5),
    ("0.5 to 1.9 mi", 0.5, 2),
    ("2 to 9.9 mi", 2, 10),
    ("10 mi and above", 10, None),
)

CORRELATION_COLUMNS = (
    "Severity",
    "Distance(mi)",
    "Duration_min",
    "Temperature(F)",
    "Humidity(%)",
    "Pressure(in)",
    "Visibility(mi)",
    "Wind_Speed(mph)",
    "Precipitation(in)",
    "Hour",
    "Road_Feature_Count",
)

ASSOCIATION_VARIABLES = {
    "Source": ("Source", "collection_process"),
    "Year": ("Year", "collection_process"),
    "End_Coordinates_Missing": ("End_Coordinates_Missing", "collection_process"),
    "Flag_Same_Event_Other_ID": ("Flag_Same_Event_Other_ID", "collection_process"),
    "State": ("State", "context"),
    "Timezone": ("Timezone", "context"),
    "Month": ("Month", "context"),
    "DayOfWeek": ("DayOfWeek", "context"),
    "Hour": ("Hour", "context"),
    "IsWeekend": ("IsWeekend", "context"),
    "Time_Of_Day": ("Time_Of_Day", "context"),
    "Weather_Bucket": ("Weather_Bucket", "context"),
    "Weather_Condition": ("Weather_Condition", "context"),
    "Wind_Dir_Bucket": ("Wind_Dir_Bucket", "context"),
    "Sunrise_Sunset": ("Sunrise_Sunset", "context"),
    "Civil_Twilight": ("Civil_Twilight", "context"),
    "Road_Feature_Count": ("Road_Feature_Count", "context"),
    **{name: (name, "context") for name in BOOLEAN_COLUMNS},
}


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def severity_mix_sql() -> str:
    counts = [f"count(*) FILTER (WHERE Severity = {value}) AS severity_{value}" for value in SEVERITY_VALUES]
    shares = [
        f"round(100.0 * count(*) FILTER (WHERE Severity = {value}) / count(*), 4) AS severity_{value}_pct"
        for value in SEVERITY_VALUES
    ]
    high = "round(100.0 * count(*) FILTER (WHERE Severity >= 3) / count(*), 4) AS severity_3_4_pct"
    return ",\n    ".join(["count(*) AS records", *counts, *shares, high])


def grouped_mix(keys: dict[str, str], where: str = "", order: str | None = None, limit: int | None = None) -> str:
    select_keys = ", ".join(f"{expression} AS {alias}" for alias, expression in keys.items())
    positions = ", ".join(str(index + 1) for index in range(len(keys)))
    where_clause = f"WHERE {where}" if where else ""
    limit_clause = f"LIMIT {limit}" if limit else ""
    return (
        f"SELECT {select_keys},\n    {severity_mix_sql()}\n"
        f"FROM {VIEW_NAME} {where_clause}\nGROUP BY {positions}\nORDER BY {order or positions} {limit_clause}"
    )


def band_expressions(column: str, bands: tuple) -> tuple[str, str]:
    label_branches = []
    order_branches = []
    for position, (label, low, high) in enumerate(bands):
        conditions = []
        if low is not None:
            conditions.append(f"{quote(column)} >= {low}")
        if high is not None:
            conditions.append(f"{quote(column)} < {high}")
        condition = " AND ".join(conditions)
        label_branches.append(f"WHEN {condition} THEN '{label}'")
        order_branches.append(f"WHEN {condition} THEN {position}")
    label_case = f"CASE {' '.join(label_branches)} ELSE 'Missing' END"
    order_case = f"CASE {' '.join(order_branches)} ELSE {len(bands)} END"
    return label_case, order_case


def band_severity_sql(column: str, bands: tuple, where: str = "") -> str:
    label_case, order_case = band_expressions(column, bands)
    where_clause = f"WHERE {where}" if where else ""
    return (
        f"SELECT '{column}' AS variable, {label_case} AS band, {order_case} AS band_order,\n    {severity_mix_sql()}\n"
        f"FROM {VIEW_NAME} {where_clause} GROUP BY 1, 2, 3"
    )


def union_ordered(parts: list[str], order: str) -> str:
    return "SELECT * FROM (\n" + "\nUNION ALL\n".join(parts) + f"\n) ORDER BY {order}"


def overview_sql() -> str:
    return f"""SELECT count(*) AS records,
    min(Start_Time) AS first_start,
    max(Start_Time) AS last_start,
    date_diff('day', min(Start_Time), max(Start_Time)) + 1 AS span_days,
    min(Year) AS first_year,
    max(Year) AS last_year,
    count(DISTINCT State) AS states,
    count(DISTINCT State || '|' || County) AS counties,
    count(DISTINCT State || '|' || City) AS cities,
    count(DISTINCT Source) AS sources,
    round(avg(Severity), 4) AS mean_severity
FROM {VIEW_NAME}"""


def severity_overall_sql() -> str:
    return f"""SELECT Severity AS severity, count(*) AS records,
    round(100.0 * count(*) / sum(count(*)) OVER (), 4) AS share_pct
FROM {VIEW_NAME} GROUP BY 1 ORDER BY 1"""


def city_concentration_sql() -> str:
    return f"""WITH city_counts AS (
    SELECT State, City, count(*) AS records FROM {VIEW_NAME} WHERE City IS NOT NULL GROUP BY 1, 2
),
ranked AS (
    SELECT records, row_number() OVER (ORDER BY records DESC, State, City) AS city_rank FROM city_counts
),
totals AS (SELECT sum(records) AS all_records, count(*) AS cities FROM ranked)
SELECT tops.top_n AS top_cities, sum(ranked.records) AS records,
    round(100.0 * sum(ranked.records) / (SELECT all_records FROM totals), 4) AS share_of_records_with_city_pct,
    (SELECT cities FROM totals) AS total_cities
FROM ranked CROSS JOIN (VALUES (1), (10), (100), (1000)) AS tops(top_n)
WHERE ranked.city_rank <= tops.top_n GROUP BY tops.top_n ORDER BY tops.top_n"""


def share_within_sql(group: str, category: str, category_expression: str | None = None) -> str:
    expression = category_expression or category
    return f"""SELECT {group} AS {group.lower()}, {expression} AS {category.lower()}, count(*) AS records,
    round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY {group}), 4) AS share_within_{group.lower()}_pct
FROM {VIEW_NAME} GROUP BY 1, 2 ORDER BY 1, 2"""


def numeric_summary_sql(columns: tuple[str, ...], where: str = "") -> str:
    parts = []
    where_clause = f"WHERE {where}" if where else ""
    for column in columns:
        name = quote(column)
        parts.append(
            f"""SELECT '{column}' AS variable, non_null, missing,
    round(100.0 * missing / total, 4) AS missing_pct, minimum,
    quantiles[1] AS p01, quantiles[2] AS p25, quantiles[3] AS median, quantiles[4] AS p75, quantiles[5] AS p99,
    maximum, mean
FROM (
    SELECT count({name}) AS non_null, count(*) - count({name}) AS missing, count(*) AS total,
        min({name}) AS minimum, quantile_cont({name}, [0.01, 0.25, 0.5, 0.75, 0.99]) AS quantiles,
        max({name}) AS maximum, round(avg({name}), 4) AS mean
    FROM {VIEW_NAME} {where_clause}
)"""
        )
    return union_ordered(parts, "1")


def histogram_sql() -> str:
    parts = []
    for column, low, high, width in HISTOGRAM_SPECS:
        name = quote(column)
        parts.append(
            f"""SELECT '{column}' AS variable,
    round(floor(least(greatest({name}, {low}), {high}) / {width}) * {width}, 4) AS bin_start,
    {width} AS bin_width, count(*) AS records
FROM {VIEW_NAME} WHERE {name} IS NOT NULL GROUP BY 1, 2"""
        )
    return union_ordered(parts, "1, 2")


def road_feature_sql() -> str:
    parts = []
    for column in BOOLEAN_COLUMNS:
        name = quote(column)
        parts.append(
            f"""SELECT '{column}' AS feature,
    CASE WHEN {name} IS NULL THEN 'Unknown' WHEN {name} THEN 'True' ELSE 'False' END AS value,
    {severity_mix_sql()}
FROM {VIEW_NAME} GROUP BY 1, 2"""
        )
    return union_ordered(parts, "1, 2")


def lighting_sql() -> str:
    parts = []
    for column in LIGHTING_COLUMNS:
        parts.append(
            f"""SELECT '{column}' AS lighting_column, coalesce({quote(column)}, 'Unavailable') AS value,
    {severity_mix_sql()}
FROM {VIEW_NAME} GROUP BY 1, 2"""
        )
    return union_ordered(parts, "1, 2")


def flagged_by_group_sql(flag_expression: str, label: str) -> str:
    return f"""SELECT Year AS year, Source AS source, count(*) AS records,
    count(*) FILTER (WHERE {flag_expression}) AS {label},
    round(100.0 * count(*) FILTER (WHERE {flag_expression}) / count(*), 4) AS {label}_pct
FROM {VIEW_NAME} GROUP BY 1, 2 ORDER BY 1, 2"""


def zero_distance_sql() -> str:
    return f"""SELECT Year AS year, Source AS source, count(*) AS records,
    count(*) FILTER (WHERE "Distance(mi)" < 0.0001) AS zero_distance,
    round(100.0 * count(*) FILTER (WHERE "Distance(mi)" < 0.0001) / count(*), 4) AS zero_distance_pct
FROM {VIEW_NAME} GROUP BY 1, 2 ORDER BY 1, 2"""


def duration_by_severity_sql() -> str:
    return f"""SELECT severity, records, quantiles[1] AS p05, quantiles[2] AS p25, quantiles[3] AS median,
    quantiles[4] AS p75, quantiles[5] AS p95, quantiles[6] AS p99, maximum, mean
FROM (
    SELECT coalesce(CAST(Severity AS VARCHAR), 'All') AS severity, count(Duration_min) AS records,
        quantile_cont(Duration_min, [0.05, 0.25, 0.5, 0.75, 0.95, 0.99]) AS quantiles,
        max(Duration_min) AS maximum, round(avg(Duration_min), 4) AS mean
    FROM {VIEW_NAME} WHERE Duration_min IS NOT NULL AND NOT Flag_End_Before_Start
    GROUP BY GROUPING SETS ((Severity), ())
) ORDER BY 1"""


def distance_by_severity_sql() -> str:
    name = quote("Distance(mi)")
    return f"""SELECT severity, records, zero_distance, zero_distance_pct,
    quantiles[1] AS median_nonzero, quantiles[2] AS p95_nonzero, quantiles[3] AS p99_nonzero, mean_nonzero
FROM (
    SELECT coalesce(CAST(Severity AS VARCHAR), 'All') AS severity, count({name}) AS records,
        count(*) FILTER (WHERE {name} < 0.0001) AS zero_distance,
        round(100.0 * count(*) FILTER (WHERE {name} < 0.0001) / count({name}), 4) AS zero_distance_pct,
        quantile_cont({name}, [0.5, 0.95, 0.99]) FILTER (WHERE {name} >= 0.0001) AS quantiles,
        round(avg({name}) FILTER (WHERE {name} >= 0.0001), 4) AS mean_nonzero
    FROM {VIEW_NAME} WHERE {name} IS NOT NULL GROUP BY GROUPING SETS ((Severity), ())
) ORDER BY 1"""


def geo_grid_sql() -> str:
    return f"""SELECT round(floor(Start_Lat * 4) / 4, 2) AS grid_lat, round(floor(Start_Lng * 4) / 4, 2) AS grid_lng,
    count(*) AS records, count(*) FILTER (WHERE Severity >= 3) AS severity_3_4_records
FROM {VIEW_NAME} GROUP BY 1, 2 ORDER BY 3 DESC"""


def missing_by_year_sql() -> str:
    columns = ",\n    ".join(
        f"round(100.0 * avg(CAST({name} AS INTEGER)), 4) AS {name.lower()}_pct" for name in MISSING_FLAG_COLUMNS
    )
    return f"SELECT Year AS year, count(*) AS records,\n    {columns}\nFROM {VIEW_NAME} GROUP BY 1 ORDER BY 1"


def correlation_sql() -> str:
    pairs = []
    for left_index, left in enumerate(CORRELATION_COLUMNS):
        for right in CORRELATION_COLUMNS[left_index + 1 :]:
            pairs.append(f"corr({quote(left)}, {quote(right)}) AS \"{left}||{right}\"")
    return f"SELECT {', '.join(pairs)} FROM {VIEW_NAME}"


def contingency_sql(expression: str) -> str:
    return f"""SELECT coalesce(CAST({quote(expression)} AS VARCHAR), 'Unknown') AS category, Severity AS severity, count(*) AS records
FROM {VIEW_NAME} GROUP BY 1, 2"""


def build_queries() -> dict[str, str]:
    duration_filter = "Duration_min IS NOT NULL AND NOT Flag_End_Before_Start"
    weather_band_parts = [band_severity_sql(column, bands) for column, bands in WEATHER_BANDS.items()]
    return {
        "overview": overview_sql(),
        "severity_overall": severity_overall_sql(),
        "by_year": grouped_mix({"year": "Year"}),
        "by_source": grouped_mix({"source": "Source"}),
        "by_year_source": grouped_mix({"year": "Year", "source": "Source"}),
        "by_state": grouped_mix({"state": "State"}, order="records DESC"),
        "state_by_year": f"SELECT State AS state, Year AS year, count(*) AS records FROM {VIEW_NAME} GROUP BY 1, 2 ORDER BY 1, 2",
        "by_county_top30": grouped_mix({"state": "State", "county": "County"}, "County IS NOT NULL", "records DESC", 30),
        "by_city_top50": grouped_mix({"state": "State", "city": "City"}, "City IS NOT NULL", "records DESC", 50),
        "by_street_top30": grouped_mix(
            {"state": "State", "city": "City", "street": "Street"}, "Street IS NOT NULL", "records DESC", 30
        ),
        "city_concentration": city_concentration_sql(),
        "by_timezone": grouped_mix({"timezone": "coalesce(Timezone, 'Unavailable')"}, order="records DESC"),
        "by_month": grouped_mix({"month": "Month", "month_name": "Month_Name"}),
        "by_year_month": grouped_mix({"year": "Year", "month": "Month"}),
        "by_quarter": grouped_mix({"quarter": "Quarter"}),
        "by_weekday": grouped_mix({"day_of_week": "DayOfWeek", "day_name": "Day_Name"}),
        "by_hour": grouped_mix({"hour": "Hour"}),
        "by_hour_weekend": grouped_mix({"is_weekend": "IsWeekend", "hour": "Hour"}),
        "by_time_of_day": grouped_mix({"time_of_day": "Time_Of_Day"}, order="records DESC"),
        "hour_by_source": share_within_sql("Source", "Hour"),
        "by_weather_bucket": grouped_mix({"weather_bucket": "Weather_Bucket"}, order="records DESC"),
        "by_weather_condition_top30": grouped_mix(
            {"weather_condition": "Weather_Condition"}, "Weather_Condition IS NOT NULL", "records DESC", 30
        ),
        "by_wind_bucket": grouped_mix({"wind_bucket": "Wind_Dir_Bucket"}, order="records DESC"),
        "weather_bucket_by_year": share_within_sql("Year", "Weather_Bucket"),
        "weather_numeric_summary": numeric_summary_sql(WEATHER_NUMERIC_COLUMNS),
        "weather_histograms": histogram_sql(),
        "weather_band_severity": union_ordered(weather_band_parts, "1, 3"),
        "road_feature_severity": road_feature_sql(),
        "by_road_feature_count": grouped_mix({"road_feature_count": "Road_Feature_Count"}),
        "lighting_severity": lighting_sql(),
        "end_coordinates_by_year_source": flagged_by_group_sql("End_Coordinates_Missing", "end_coordinates_missing"),
        "geo_grid": geo_grid_sql(),
        "duration_by_severity": duration_by_severity_sql(),
        "duration_band_severity": union_ordered([band_severity_sql("Duration_min", DURATION_BANDS, duration_filter)], "1, 3"),
        "distance_by_severity": distance_by_severity_sql(),
        "distance_band_severity": union_ordered([band_severity_sql("Distance(mi)", DISTANCE_BANDS)], "1, 3"),
        "zero_distance_by_year_source": zero_distance_sql(),
        "missing_by_year": missing_by_year_sql(),
        "same_event_severity": grouped_mix({"flag_same_event_other_id": "Flag_Same_Event_Other_ID"}),
        "same_event_by_year_source": flagged_by_group_sql("Flag_Same_Event_Other_ID", "same_event_flagged"),
    }
