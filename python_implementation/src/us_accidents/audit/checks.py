from dataclasses import dataclass, field
from typing import Any

import duckdb

from us_accidents.data.profiling import (
    NUMERIC_KINDS,
    SENTINEL_SQL,
    TEXT_KINDS,
    ColumnSpec,
    percentage,
    quote_identifier,
    severity_sql,
    timestamp_sql,
)
from us_accidents.data.schema import (
    CATEGORICAL_AUDIT_COLUMNS,
    DATASET_FIRST_DATE,
    DATASET_LAST_DATE_EXCLUSIVE,
    DISTANCE_COLUMN,
    DUPLICATE_EVENT_KEY_COLUMNS,
    END_TIME_COLUMN,
    EXPECTED_RAW_COLUMNS,
    FORMAT_PATTERN_COLUMNS,
    HIGH_CARDINALITY_COLUMNS,
    ID_COLUMN,
    LATITUDE_RANGE,
    LONGITUDE_RANGE,
    MAXIMUM_LISTED_CATEGORY_VALUES,
    NORMALIZATION_COLUMNS,
    NUMERIC_RULES,
    RARE_CATEGORY_RECORDS,
    SOURCE_COLUMN,
    START_TIME_COLUMN,
    STATE_COLUMN,
    TEXT_HYGIENE_EXCLUDED_COLUMNS,
    UNITED_STATES_LATITUDE_RANGE,
    UNITED_STATES_LONGITUDE_RANGE,
    WEATHER_TIMESTAMP_COLUMN,
)

NON_ASCII_PATTERN = r"[^\x00-\x7F]"
WHITESPACE_PATTERN = r"\s+"


@dataclass
class CheckResult:
    area: str
    tables: dict[str, list[dict]] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)


def fetch_dicts(connection: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cursor = connection.execute(sql)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def fetch_one_dict(connection: duckdb.DuckDBPyConnection, sql: str) -> dict:
    return fetch_dicts(connection, sql)[0]


def number_sql(name: str) -> str:
    return f"TRY_CAST({quote_identifier(name)} AS DOUBLE)"


def text_sql(name: str) -> str:
    return f"CAST({quote_identifier(name)} AS VARCHAR)"


def missing_sql(spec: ColumnSpec) -> str:
    if spec.kind in TEXT_KINDS:
        return (
            f"({spec.identifier} IS NULL OR trim({spec.text_expression}) = '' "
            f"OR lower(trim({spec.text_expression})) IN ('unknown', {SENTINEL_SQL}))"
        )
    return f"({spec.identifier} IS NULL)"


def check_schema(specs: list[ColumnSpec]) -> CheckResult:
    present = {spec.name: spec for spec in specs}
    rows = []
    for name in EXPECTED_RAW_COLUMNS:
        spec = present.get(name)
        rows.append(
            {
                "column": name,
                "expected": True,
                "present": spec is not None,
                "kind": spec.kind if spec else None,
                "duckdb_type": spec.duckdb_type if spec else None,
            }
        )
    for spec in specs:
        if spec.name not in EXPECTED_RAW_COLUMNS:
            rows.append(
                {"column": spec.name, "expected": False, "present": True, "kind": spec.kind, "duckdb_type": spec.duckdb_type}
            )
    metrics = {
        "missing_expected_columns": [name for name in EXPECTED_RAW_COLUMNS if name not in present],
        "unexpected_columns": [spec.name for spec in specs if spec.name not in EXPECTED_RAW_COLUMNS],
    }
    return CheckResult("schema", {"schema_check": rows}, metrics)


def check_type_conformance(profile_columns: list[dict]) -> CheckResult:
    rows = []
    for column in profile_columns:
        kind = column["kind"]
        if kind == "numeric_text":
            count = column.get("non_numeric_count")
        elif kind == "boolean_text":
            count = column.get("non_boolean_count")
        elif kind == "timestamp_text":
            count = column.get("unparsable_count")
        else:
            continue
        rows.append(
            {
                "column": column["column"],
                "kind": kind,
                "non_conforming_count": count,
                "non_conforming_pct": percentage(count, column["rows"]),
            }
        )
    return CheckResult("types", {"type_conformance": rows}, {})


def check_duplicates(connection: duckdb.DuckDBPyConnection, specs: list[ColumnSpec], names: set[str]) -> CheckResult:
    result = CheckResult("duplicates")
    if ID_COLUMN not in names:
        result.metrics["id_column_present"] = False
        return result
    identifier = quote_identifier(ID_COLUMN)
    coalesced = [f"coalesce({spec.text_expression}, '<NULL>')" for spec in specs]
    distinct_columns = ", ".join(f"count(DISTINCT {expression}) AS d{index}" for index, expression in enumerate(coalesced))
    connection.execute(
        f"CREATE OR REPLACE TEMP TABLE duplicate_id_detail AS "
        f"SELECT {identifier} AS record_id, count(*) AS n_rows, "
        f"count(DISTINCT row({', '.join(coalesced)})) AS n_distinct_rows, {distinct_columns} "
        f"FROM source WHERE {identifier} IN "
        f"(SELECT {identifier} FROM source GROUP BY 1 HAVING count(*) > 1) "
        f"GROUP BY {identifier}"
    )
    summary = fetch_one_dict(
        connection,
        "SELECT count(*) AS groups, coalesce(sum(n_rows), 0) AS rows_in_groups, "
        "coalesce(sum(n_rows - n_distinct_rows), 0) AS exact_duplicate_extra_rows, "
        "count(*) FILTER (WHERE n_distinct_rows = 1) AS identical_groups, "
        "count(*) FILTER (WHERE n_distinct_rows > 1) AS conflicting_groups "
        "FROM duplicate_id_detail",
    )
    result.metrics.update(
        {
            "duplicate_id_groups": summary["groups"],
            "rows_in_duplicate_id_groups": summary["rows_in_groups"],
            "extra_rows_from_duplicate_ids": summary["rows_in_groups"] - summary["groups"],
            "exact_duplicate_extra_rows": summary["exact_duplicate_extra_rows"],
            "identical_duplicate_groups": summary["identical_groups"],
            "conflicting_duplicate_groups": summary["conflicting_groups"],
        }
    )
    difference_counts = ", ".join(
        f"count(*) FILTER (WHERE d{index} > 1) AS d{index}" for index in range(len(specs))
    )
    differences = fetch_one_dict(connection, f"SELECT {difference_counts} FROM duplicate_id_detail")
    result.tables["duplicate_column_differences"] = [
        {"column": spec.name, "groups_where_values_differ": differences[f"d{index}"]}
        for index, spec in enumerate(specs)
        if differences[f"d{index}"]
    ]
    result.tables["duplicate_ids"] = fetch_dicts(
        connection,
        "SELECT record_id, n_rows, n_distinct_rows FROM duplicate_id_detail ORDER BY n_rows DESC, record_id LIMIT 200",
    )

    key_columns = [name for name in DUPLICATE_EVENT_KEY_COLUMNS if name in names]
    if len(key_columns) >= 3:
        keys = ", ".join(quote_identifier(name) for name in key_columns)
        sources = f"count(DISTINCT {quote_identifier(SOURCE_COLUMN)})" if SOURCE_COLUMN in names else "1"
        event = fetch_one_dict(
            connection,
            f"SELECT count(*) AS groups, coalesce(sum(n - 1), 0) AS extra_rows, "
            f"count(*) FILTER (WHERE sources > 1) AS multi_source_groups FROM "
            f"(SELECT count(*) AS n, {sources} AS sources FROM source GROUP BY {keys} HAVING count(*) > 1)",
        )
        result.metrics["same_event_key_columns"] = key_columns
        result.metrics["same_event_groups"] = event["groups"]
        result.metrics["same_event_extra_rows"] = event["extra_rows"]
        result.metrics["same_event_multi_source_groups"] = event["multi_source_groups"]
    return result


def coordinate_row(connection: duckdb.DuckDBPyConnection, prefix: str, names: set[str]) -> dict | None:
    latitude_name, longitude_name = f"{prefix}_Lat", f"{prefix}_Lng"
    if latitude_name not in names or longitude_name not in names:
        return None
    lat, lng = number_sql(latitude_name), number_sql(longitude_name)
    valid = f"{lat} BETWEEN {LATITUDE_RANGE[0]} AND {LATITUDE_RANGE[1]} AND {lng} BETWEEN {LONGITUDE_RANGE[0]} AND {LONGITUDE_RANGE[1]}"
    outside_box = (
        f"({lat} NOT BETWEEN {UNITED_STATES_LATITUDE_RANGE[0]} AND {UNITED_STATES_LATITUDE_RANGE[1]} "
        f"OR {lng} NOT BETWEEN {UNITED_STATES_LONGITUDE_RANGE[0]} AND {UNITED_STATES_LONGITUDE_RANGE[1]})"
    )
    row = fetch_one_dict(
        connection,
        f"SELECT count(*) AS rows, "
        f"count(*) FILTER (WHERE {lat} IS NULL OR {lng} IS NULL) AS null_count, "
        f"count(*) FILTER (WHERE {lat} IS NOT NULL AND {lng} IS NOT NULL AND NOT ({valid})) AS invalid_range_count, "
        f"count(*) FILTER (WHERE {lat} = 0 AND {lng} = 0) AS zero_pair_count, "
        f"count(*) FILTER (WHERE ({valid}) AND {outside_box}) AS outside_united_states_box_count, "
        f"min({lat}) AS lat_min, max({lat}) AS lat_max, min({lng}) AS lng_min, max({lng}) AS lng_max "
        f"FROM source",
    )
    row["coordinate"] = prefix
    row["null_pct"] = percentage(row["null_count"], row["rows"])
    return row


def check_coordinates(connection: duckdb.DuckDBPyConnection, names: set[str]) -> CheckResult:
    result = CheckResult("coordinates")
    rows = [row for row in (coordinate_row(connection, prefix, names) for prefix in ("Start", "End")) if row]
    result.tables["coordinate_checks"] = rows
    for row in rows:
        prefix = row["coordinate"].lower()
        result.metrics[f"{prefix}_null_count"] = row["null_count"]
        result.metrics[f"{prefix}_invalid_range_count"] = row["invalid_range_count"]
        result.metrics[f"{prefix}_zero_pair_count"] = row["zero_pair_count"]
        result.metrics[f"{prefix}_outside_united_states_box_count"] = row["outside_united_states_box_count"]
    if {"Start_Lat", "Start_Lng", STATE_COLUMN} <= names:
        lat, lng = number_sql("Start_Lat"), number_sql("Start_Lng")
        state = text_sql(STATE_COLUMN)
        result.tables["state_coordinate_extents"] = fetch_dicts(
            connection,
            f"SELECT {state} AS state, count(*) AS records, "
            f"min({lat}) AS lat_min, approx_quantile({lat}, 0.01) AS lat_p01, "
            f"approx_quantile({lat}, 0.99) AS lat_p99, max({lat}) AS lat_max, "
            f"min({lng}) AS lng_min, approx_quantile({lng}, 0.01) AS lng_p01, "
            f"approx_quantile({lng}, 0.99) AS lng_p99, max({lng}) AS lng_max "
            f"FROM source GROUP BY 1 ORDER BY 2 DESC",
        )
    return result


def check_timestamps(connection: duckdb.DuckDBPyConnection, names: set[str]) -> CheckResult:
    result = CheckResult("timestamps")
    if START_TIME_COLUMN in names and END_TIME_COLUMN in names:
        start, end = timestamp_sql(START_TIME_COLUMN), timestamp_sql(END_TIME_COLUMN)
        minutes = f"date_diff('minute', {start}, {end})"
        row = fetch_one_dict(
            connection,
            f"SELECT count(*) FILTER (WHERE {start} IS NOT NULL AND {end} IS NOT NULL) AS both_parseable, "
            f"count(*) FILTER (WHERE {end} < {start}) AS end_before_start, "
            f"count(*) FILTER (WHERE {end} = {start}) AS end_equals_start, "
            f"min({minutes}) AS duration_min, approx_quantile({minutes}, 0.5) AS duration_median, "
            f"approx_quantile({minutes}, 0.9) AS duration_p90, approx_quantile({minutes}, 0.99) AS duration_p99, "
            f"max({minutes}) AS duration_max, "
            f"count(*) FILTER (WHERE {minutes} > 1440) AS duration_over_1_day, "
            f"count(*) FILTER (WHERE {minutes} > 10080) AS duration_over_7_days, "
            f"count(*) FILTER (WHERE {minutes} > 43200) AS duration_over_30_days, "
            f"count(*) FILTER (WHERE {start} < TIMESTAMP '{DATASET_FIRST_DATE}' "
            f"OR {start} >= TIMESTAMP '{DATASET_LAST_DATE_EXCLUSIVE}') AS start_outside_expected_window "
            f"FROM source",
        )
        result.metrics.update(row)
    if START_TIME_COLUMN in names and WEATHER_TIMESTAMP_COLUMN in names:
        start, weather = timestamp_sql(START_TIME_COLUMN), timestamp_sql(WEATHER_TIMESTAMP_COLUMN)
        minutes = f"date_diff('minute', {weather}, {start})"
        row = fetch_one_dict(
            connection,
            f"SELECT count(*) FILTER (WHERE {weather} IS NOT NULL AND {start} IS NOT NULL) AS weather_comparable, "
            f"approx_quantile({minutes}, 0.01) AS weather_lag_p01_minutes, "
            f"approx_quantile({minutes}, 0.5) AS weather_lag_median_minutes, "
            f"approx_quantile({minutes}, 0.99) AS weather_lag_p99_minutes, "
            f"count(*) FILTER (WHERE {weather} > {start}) AS weather_after_start, "
            f"count(*) FILTER (WHERE abs({minutes}) > 1440) AS weather_more_than_1_day_from_start "
            f"FROM source",
        )
        result.metrics.update(row)
    return result


def check_numeric_ranges(connection: duckdb.DuckDBPyConnection, specs: list[ColumnSpec], row_count: int) -> CheckResult:
    result = CheckResult("numeric_ranges")
    rule_specs = [spec for spec in specs if spec.kind in NUMERIC_KINDS and spec.name in NUMERIC_RULES]
    rows = []
    extremes = []
    for spec in rule_specs:
        lower, upper = NUMERIC_RULES[spec.name]
        number = spec.number_expression
        counts = fetch_one_dict(
            connection,
            f"SELECT count(*) FILTER (WHERE {number} < {lower}) AS below_min, "
            f"count(*) FILTER (WHERE {number} > {upper}) AS above_max, "
            f"count(*) FILTER (WHERE {number} IS NOT NULL) AS non_null FROM source",
        )
        rows.append({"column": spec.name, "rule_min": lower, "rule_max": upper, "rows": row_count, **counts})
        for direction, order in (("highest", "DESC"), ("lowest", "ASC")):
            values = connection.execute(
                f"SELECT n, count(*) FROM (SELECT {number} AS n FROM source) "
                f"WHERE n IS NOT NULL AND NOT isnan(n) GROUP BY 1 ORDER BY 1 {order} LIMIT 5"
            ).fetchall()
            for rank, (value, records) in enumerate(values, start=1):
                extremes.append(
                    {"column": spec.name, "direction": direction, "rank": rank, "value": value, "records": records}
                )
    result.tables["numeric_rules"] = rows
    result.tables["extreme_values"] = extremes

    if DISTANCE_COLUMN in {spec.name for spec in specs}:
        distance = number_sql(DISTANCE_COLUMN)
        overall = fetch_one_dict(
            connection,
            f"SELECT count(*) FILTER (WHERE {distance} = 0) AS zero_rows, "
            f"count(*) FILTER (WHERE {distance} IS NULL) AS null_rows FROM source",
        )
        result.metrics["zero_distance_rows"] = overall["zero_rows"]
        result.metrics["zero_distance_pct"] = percentage(overall["zero_rows"], row_count)
        names = {spec.name for spec in specs}
        groupings = []
        if SOURCE_COLUMN in names:
            groupings.append(("zero_distance_by_source", "source", text_sql(SOURCE_COLUMN)))
        if START_TIME_COLUMN in names:
            groupings.append(("zero_distance_by_year", "year", f"year({timestamp_sql(START_TIME_COLUMN)})"))
        for table_name, label, group_sql in groupings:
            rows = fetch_dicts(
                connection,
                f"SELECT {group_sql} AS {label}, count(*) AS rows, "
                f"count(*) FILTER (WHERE {distance} = 0) AS zero_rows, "
                f"count(*) FILTER (WHERE {distance} IS NULL) AS null_rows FROM source GROUP BY 1 ORDER BY 1",
            )
            for row in rows:
                row["zero_pct"] = percentage(row["zero_rows"], row["rows"])
            result.tables[table_name] = rows
    return result


def check_categories(connection: duckdb.DuckDBPyConnection, names: set[str], row_count: int) -> CheckResult:
    result = CheckResult("categories")
    value_rows: list[dict] = []
    for name in CATEGORICAL_AUDIT_COLUMNS:
        if name not in names:
            continue
        text = text_sql(name)
        distinct = connection.execute(f"SELECT count(DISTINCT {text}) FROM source").fetchone()[0]
        result.metrics[f"{name}_distinct"] = distinct
        if distinct > MAXIMUM_LISTED_CATEGORY_VALUES:
            continue
        rows = connection.execute(
            f"SELECT {text} AS value, count(*) AS records FROM source GROUP BY 1 ORDER BY 2 DESC, 1"
        ).fetchall()
        for value, records in rows:
            value_rows.append(
                {
                    "column": name,
                    "value": "<NULL>" if value is None else value,
                    "records": records,
                    "share_percent": percentage(records, row_count),
                    "is_rare": records < RARE_CATEGORY_RECORDS,
                }
            )
    result.tables["categorical_values"] = value_rows
    result.metrics["rare_category_values"] = sum(1 for row in value_rows if row["is_rare"])

    for name in HIGH_CARDINALITY_COLUMNS:
        if name in names:
            result.metrics[f"{name}_distinct"] = connection.execute(
                f"SELECT count(DISTINCT {text_sql(name)}) FROM source"
            ).fetchone()[0]

    variant_rows: list[dict] = []
    for name in NORMALIZATION_COLUMNS:
        if name not in names:
            continue
        text = text_sql(name)
        normalized = f"lower(trim(regexp_replace({text}, '{WHITESPACE_PATTERN}', ' ', 'g')))"
        grouped = (
            f"FROM source WHERE {text} IS NOT NULL GROUP BY {normalized} "
            f"HAVING count(DISTINCT {text}) > 1"
        )
        total = connection.execute(f"SELECT count(*) FROM (SELECT 1 {grouped})").fetchone()[0]
        result.metrics[f"{name}_normalization_variant_groups"] = total
        if total:
            variant_rows.extend(
                fetch_dicts(
                    connection,
                    f"SELECT '{name}' AS \"column\", {normalized} AS normalized_value, "
                    f"count(DISTINCT {text}) AS variant_count, count(*) AS records, "
                    f"array_to_string(list_slice(list(DISTINCT {text}), 1, 5), ' | ') AS example_variants "
                    f"{grouped} ORDER BY records DESC LIMIT 100",
                )
            )
    result.tables["normalization_variants"] = variant_rows

    pattern_rows: list[dict] = []
    for name in FORMAT_PATTERN_COLUMNS:
        if name not in names:
            continue
        text = text_sql(name)
        shape = f"regexp_replace(regexp_replace({text}, '[0-9]', '9', 'g'), '[A-Za-z]', 'a', 'g')"
        rows = connection.execute(
            f"SELECT {shape} AS pattern, count(*) AS records FROM source WHERE {text} IS NOT NULL "
            f"GROUP BY 1 ORDER BY 2 DESC LIMIT 10"
        ).fetchall()
        distinct_patterns = connection.execute(
            f"SELECT count(DISTINCT {shape}) FROM source WHERE {text} IS NOT NULL"
        ).fetchone()[0]
        result.metrics[f"{name}_distinct_patterns"] = distinct_patterns
        for rank, (pattern, records) in enumerate(rows, start=1):
            pattern_rows.append({"column": name, "rank": rank, "pattern": pattern, "records": records})
    result.tables["format_patterns"] = pattern_rows
    return result


def check_text_hygiene(connection: duckdb.DuckDBPyConnection, specs: list[ColumnSpec], row_count: int) -> CheckResult:
    result = CheckResult("text_hygiene")
    text_specs = [
        spec for spec in specs if spec.kind == "text" and spec.name not in TEXT_HYGIENE_EXCLUDED_COLUMNS
    ]
    if not text_specs:
        return result
    items = []
    for position, spec in enumerate(text_specs):
        text = spec.text_expression
        items.append(f"count(*) FILTER (WHERE {text} <> trim({text})) AS p{position}")
        items.append(f"count(*) FILTER (WHERE strpos({text}, '  ') > 0) AS s{position}")
        items.append(f"count(*) FILTER (WHERE regexp_matches({text}, '{NON_ASCII_PATTERN}')) AS a{position}")
    values = fetch_one_dict(connection, "SELECT " + ", ".join(items) + " FROM source")
    rows = []
    for position, spec in enumerate(text_specs):
        rows.append(
            {
                "column": spec.name,
                "padded_count": values[f"p{position}"],
                "double_space_count": values[f"s{position}"],
                "non_ascii_count": values[f"a{position}"],
            }
        )
    result.tables["text_hygiene"] = rows
    return result


def check_coverage(connection: duckdb.DuckDBPyConnection, names: set[str]) -> CheckResult:
    result = CheckResult("coverage")
    if START_TIME_COLUMN not in names:
        return result
    start = timestamp_sql(START_TIME_COLUMN)
    if SOURCE_COLUMN in names:
        source = text_sql(SOURCE_COLUMN)
        states = f"count(DISTINCT {text_sql(STATE_COLUMN)})" if STATE_COLUMN in names else "NULL"
        result.tables["records_by_year_source"] = fetch_dicts(
            connection,
            f"SELECT year({start}) AS year, {source} AS source, count(*) AS records FROM source GROUP BY 1, 2 ORDER BY 1, 2",
        )
        result.tables["coverage_by_source"] = fetch_dicts(
            connection,
            f"SELECT {source} AS source, count(*) AS records, CAST(min({start}) AS VARCHAR) AS first_start, "
            f"CAST(max({start}) AS VARCHAR) AS last_start, {states} AS states, "
            f"count(DISTINCT year({start})) AS years FROM source GROUP BY 1 ORDER BY 2 DESC",
        )
    if STATE_COLUMN in names:
        sources = f"count(DISTINCT {text_sql(SOURCE_COLUMN)})" if SOURCE_COLUMN in names else "NULL"
        result.tables["coverage_by_state"] = fetch_dicts(
            connection,
            f"SELECT {text_sql(STATE_COLUMN)} AS state, count(*) AS records, CAST(min({start}) AS VARCHAR) AS first_start, "
            f"CAST(max({start}) AS VARCHAR) AS last_start, count(DISTINCT year({start})) AS years, "
            f"{sources} AS sources FROM source GROUP BY 1 ORDER BY 2 DESC",
        )
    return result


def check_missing_groups(
    connection: duckdb.DuckDBPyConnection, specs: list[ColumnSpec], profile_columns: list[dict]
) -> CheckResult:
    result = CheckResult("missing")
    names = {spec.name for spec in specs}
    totals = {}
    rows = []
    for column in profile_columns:
        missing = (
            (column.get("null_count") or 0)
            + (column.get("blank_count") or 0)
            + (column.get("unknown_count") or 0)
            + (column.get("sentinel_count") or 0)
        )
        totals[column["column"]] = missing
        rows.append(
            {
                "column": column["column"],
                "kind": column["kind"],
                "rows": column["rows"],
                "null_count": column["null_count"],
                "blank_count": column.get("blank_count"),
                "unknown_count": column.get("unknown_count"),
                "sentinel_count": column.get("sentinel_count"),
                "other_count": column.get("other_count"),
                "missing_total": missing,
                "missing_pct": percentage(missing, column["rows"]),
            }
        )
    rows.sort(key=lambda row: row["missing_pct"] or 0, reverse=True)
    result.tables["missing_values"] = rows

    affected = [spec for spec in specs if totals.get(spec.name)]
    dimensions = []
    if START_TIME_COLUMN in names:
        dimensions.append(("year", f"year({timestamp_sql(START_TIME_COLUMN)})"))
    if SOURCE_COLUMN in names:
        dimensions.append(("source", text_sql(SOURCE_COLUMN)))
    if STATE_COLUMN in names:
        dimensions.append(("state", text_sql(STATE_COLUMN)))
    severity = severity_sql(names)
    if severity is not None:
        dimensions.append(("severity", severity))

    grouped_rows: list[dict] = []
    for dimension, group_sql in dimensions:
        if not affected:
            break
        items = [f"count(*) FILTER (WHERE {missing_sql(spec)}) AS m{position}" for position, spec in enumerate(affected)]
        fetched = fetch_dicts(
            connection,
            f"SELECT {group_sql} AS group_value, count(*) AS group_rows, {', '.join(items)} "
            f"FROM source GROUP BY 1 ORDER BY 1",
        )
        for record in fetched:
            group_value = "<missing>" if record["group_value"] is None else record["group_value"]
            for position, spec in enumerate(affected):
                grouped_rows.append(
                    {
                        "dimension": dimension,
                        "group": group_value,
                        "column": spec.name,
                        "rows": record["group_rows"],
                        "missing": record[f"m{position}"],
                        "missing_pct": percentage(record[f"m{position}"], record["group_rows"]),
                    }
                )
    result.tables["missing_by_group"] = grouped_rows
    return result
