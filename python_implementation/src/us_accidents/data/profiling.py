import logging
import time
from dataclasses import dataclass

import duckdb

from us_accidents.data.schema import (
    EXPECTED_BOOLEAN_COLUMNS,
    EXPECTED_NUMERIC_COLUMNS,
    EXPECTED_TIMESTAMP_COLUMNS,
    CATEGORY_REPORT_COLUMNS,
    ID_COLUMN,
    NUMERIC_TYPE_PREFIXES,
    OTHER_TEXT,
    SENTINEL_TEXTS,
    SEVERITY_COLUMN,
    SOURCE_COLUMN,
    START_TIME_COLUMN,
    UNKNOWN_TEXT,
)

LOGGER = logging.getLogger("us_accidents")

TEXT_KINDS = frozenset({"text", "numeric_text", "boolean_text", "timestamp_text"})
NUMERIC_KINDS = frozenset({"numeric", "numeric_text"})
BOOLEAN_KINDS = frozenset({"boolean", "boolean_text"})
TIMESTAMP_KINDS = frozenset({"timestamp", "timestamp_text"})

SENTINEL_SQL = ", ".join(f"'{text}'" for text in SENTINEL_TEXTS)

COLUMN_PROFILE_FIELDS = [
    "column",
    "kind",
    "duckdb_type",
    "rows",
    "null_count",
    "null_pct",
    "blank_count",
    "unknown_count",
    "other_count",
    "sentinel_count",
    "distinct_approx",
    "max_length",
    "minimum",
    "q01",
    "median",
    "q99",
    "maximum",
    "mean",
    "zero_count",
    "zero_pct",
    "negative_count",
    "nan_count",
    "non_numeric_count",
    "true_count",
    "false_count",
    "non_boolean_count",
    "unparsable_count",
    "extended_format_count",
]


def quote_identifier(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def timestamp_sql(name: str) -> str:
    text = f"CAST({quote_identifier(name)} AS VARCHAR)"
    return f"TRY_CAST(substr({text}, 1, 19) AS TIMESTAMP)"


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    duckdb_type: str
    kind: str

    @property
    def identifier(self) -> str:
        return quote_identifier(self.name)

    @property
    def text_expression(self) -> str:
        return f"CAST({self.identifier} AS VARCHAR)"

    @property
    def number_expression(self) -> str:
        return f"TRY_CAST({self.identifier} AS DOUBLE)"

    @property
    def timestamp_expression(self) -> str:
        return timestamp_sql(self.name)


def classify_column(name: str, duckdb_type: str) -> str:
    upper_type = duckdb_type.upper()
    if upper_type == "BOOLEAN":
        return "boolean"
    if upper_type.startswith(NUMERIC_TYPE_PREFIXES):
        return "numeric"
    if upper_type.startswith(("TIMESTAMP", "DATE")):
        return "timestamp"
    if name in EXPECTED_NUMERIC_COLUMNS:
        return "numeric_text"
    if name in EXPECTED_BOOLEAN_COLUMNS:
        return "boolean_text"
    if name in EXPECTED_TIMESTAMP_COLUMNS:
        return "timestamp_text"
    return "text"


def metric_expressions(spec: ColumnSpec) -> dict[str, str]:
    identifier = spec.identifier
    text = spec.text_expression
    metrics = {
        "null_count": f"count(*) - count({identifier})",
        "distinct_approx": f"approx_count_distinct({identifier})",
    }
    if spec.kind in TEXT_KINDS:
        metrics["blank_count"] = f"count(*) FILTER (WHERE trim({text}) = '')"
        metrics["unknown_count"] = f"count(*) FILTER (WHERE lower(trim({text})) = '{UNKNOWN_TEXT}')"
        metrics["other_count"] = f"count(*) FILTER (WHERE lower(trim({text})) = '{OTHER_TEXT}')"
        metrics["sentinel_count"] = f"count(*) FILTER (WHERE lower(trim({text})) IN ({SENTINEL_SQL}))"
        metrics["max_length"] = f"max(length({text}))"
    if spec.kind in NUMERIC_KINDS:
        number = spec.number_expression
        metrics["minimum"] = f"min({number})"
        metrics["q01"] = f"approx_quantile({number}, 0.01)"
        metrics["median"] = f"approx_quantile({number}, 0.5)"
        metrics["q99"] = f"approx_quantile({number}, 0.99)"
        metrics["maximum"] = f"max({number})"
        metrics["mean"] = f"avg({number})"
        metrics["zero_count"] = f"count(*) FILTER (WHERE {number} = 0)"
        metrics["negative_count"] = f"count(*) FILTER (WHERE {number} < 0)"
        metrics["nan_count"] = f"count(*) FILTER (WHERE isnan({number}))"
    if spec.kind == "numeric_text":
        metrics["non_numeric_count"] = (
            f"count(*) FILTER (WHERE {identifier} IS NOT NULL AND trim({text}) <> '' "
            f"AND {spec.number_expression} IS NULL)"
        )
    if spec.kind in BOOLEAN_KINDS:
        metrics["true_count"] = f"count(*) FILTER (WHERE lower(trim({text})) = 'true')"
        metrics["false_count"] = f"count(*) FILTER (WHERE lower(trim({text})) = 'false')"
        metrics["non_boolean_count"] = (
            f"count(*) FILTER (WHERE {identifier} IS NOT NULL AND lower(trim({text})) NOT IN ('true', 'false'))"
        )
    if spec.kind in TIMESTAMP_KINDS:
        timestamp = spec.timestamp_expression
        metrics["minimum"] = f"CAST(min({timestamp}) AS VARCHAR)"
        metrics["maximum"] = f"CAST(max({timestamp}) AS VARCHAR)"
        metrics["unparsable_count"] = f"count(*) FILTER (WHERE {identifier} IS NOT NULL AND {timestamp} IS NULL)"
        metrics["extended_format_count"] = f"count(*) FILTER (WHERE length({text}) > 19)"
    return metrics


def percentage(part: int | None, total: int) -> float | None:
    if part is None or total == 0:
        return None
    return round(100 * part / total, 4)


def load_column_specs(connection: duckdb.DuckDBPyConnection) -> list[ColumnSpec]:
    described = connection.execute("DESCRIBE SELECT * FROM source").fetchall()
    return [ColumnSpec(row[0], row[1], classify_column(row[0], row[1])) for row in described]


def profile_columns(
    connection: duckdb.DuckDBPyConnection,
    specs: list[ColumnSpec],
    row_count: int,
    batch_size: int,
) -> list[dict]:
    profiles: list[dict] = []
    batch_total = (len(specs) + batch_size - 1) // batch_size
    for batch_index, start in enumerate(range(0, len(specs), batch_size), start=1):
        batch_started = time.perf_counter()
        batch = specs[start : start + batch_size]
        batch_metrics = [metric_expressions(spec) for spec in batch]
        select_items = [
            f"{expression} AS m{position}_{metric}"
            for position, metrics in enumerate(batch_metrics)
            for metric, expression in metrics.items()
        ]
        cursor = connection.execute("SELECT " + ", ".join(select_items) + " FROM source")
        values = dict(zip([column[0] for column in cursor.description], cursor.fetchone()))
        for position, spec in enumerate(batch):
            profile = {
                "column": spec.name,
                "kind": spec.kind,
                "duckdb_type": spec.duckdb_type,
                "rows": row_count,
            }
            for metric in batch_metrics[position]:
                profile[metric] = values[f"m{position}_{metric}"]
            profile["null_pct"] = percentage(profile["null_count"], row_count)
            profile["zero_pct"] = percentage(profile.get("zero_count"), row_count)
            profiles.append(profile)
        LOGGER.info(
            "column batch %d/%d finished in %.1fs", batch_index, batch_total, time.perf_counter() - batch_started
        )
    return profiles


def severity_sql(names: set[str]) -> str | None:
    if SEVERITY_COLUMN not in names:
        return None
    number = f"TRY_CAST({quote_identifier(SEVERITY_COLUMN)} AS DOUBLE)"
    return f"CASE WHEN {number} IN (1, 2, 3, 4) THEN CAST({number} AS INTEGER) END"


def severity_distribution(connection: duckdb.DuckDBPyConnection, severity: str, row_count: int) -> list[dict]:
    rows = connection.execute(
        f"SELECT {severity} AS severity, count(*) AS records FROM source GROUP BY 1 ORDER BY 1"
    ).fetchall()
    return [
        {
            "severity": "invalid_or_missing" if value is None else str(value),
            "records": records,
            "share_percent": percentage(records, row_count),
        }
        for value, records in rows
    ]


def severity_breakdown(
    connection: duckdb.DuckDBPyConnection, group_sql: str, group_label: str, severity: str
) -> list[dict]:
    rows = connection.execute(
        f"SELECT {group_sql} AS group_value, {severity} AS severity, count(*) AS records "
        f"FROM source GROUP BY 1, 2 ORDER BY 1, 2"
    ).fetchall()
    group_totals: dict = {}
    for group_value, _, records in rows:
        group_totals[group_value] = group_totals.get(group_value, 0) + records
    return [
        {
            group_label: "<missing>" if group_value is None else group_value,
            "severity": "invalid_or_missing" if value is None else str(value),
            "records": records,
            "share_of_group_percent": percentage(records, group_totals[group_value]),
        }
        for group_value, value, records in rows
    ]


def top_categories(connection: duckdb.DuckDBPyConnection, names: set[str], row_count: int) -> list[dict]:
    results: list[dict] = []
    for name in CATEGORY_REPORT_COLUMNS:
        if name not in names:
            continue
        limit = 60 if name == "State" else 30
        rows = connection.execute(
            f"SELECT CAST({quote_identifier(name)} AS VARCHAR) AS value, count(*) AS records "
            f"FROM source GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT {limit}"
        ).fetchall()
        for rank, (value, records) in enumerate(rows, start=1):
            results.append(
                {
                    "column": name,
                    "rank": rank,
                    "value": "<NULL>" if value is None else value,
                    "records": records,
                    "share_percent": percentage(records, row_count),
                }
            )
    return results


def identifier_summary(connection: duckdb.DuckDBPyConnection, row_count: int) -> dict:
    identifier = quote_identifier(ID_COLUMN)
    non_null, distinct = connection.execute(
        f"SELECT count({identifier}), count(DISTINCT {identifier}) FROM source"
    ).fetchone()
    return {
        "present": True,
        "null_count": row_count - non_null,
        "distinct_count": distinct,
        "duplicate_id_rows": non_null - distinct,
    }


def start_time_summary(connection: duckdb.DuckDBPyConnection) -> dict:
    expression = timestamp_sql(START_TIME_COLUMN)
    earliest, latest, unparsable = connection.execute(
        f"SELECT CAST(min({expression}) AS VARCHAR), CAST(max({expression}) AS VARCHAR), "
        f"count(*) FILTER (WHERE {quote_identifier(START_TIME_COLUMN)} IS NOT NULL AND {expression} IS NULL) "
        f"FROM source"
    ).fetchone()
    return {"earliest": earliest, "latest": latest, "unparsable_count": unparsable}


def profile_source(connection: duckdb.DuckDBPyConnection, batch_size: int) -> dict:
    started = time.perf_counter()
    specs = load_column_specs(connection)
    names = {spec.name for spec in specs}
    row_count = connection.execute("SELECT count(*) FROM source").fetchone()[0]
    LOGGER.info("rows: %d, columns: %d", row_count, len(specs))

    severity = severity_sql(names)
    summary: dict = {
        "rows": row_count,
        "columns": len(specs),
        "column_names": [spec.name for spec in specs],
        "id": {"present": False},
        "start_time": None,
        "severity_invalid_or_missing": None,
    }
    if ID_COLUMN in names:
        summary["id"] = identifier_summary(connection, row_count)
    if START_TIME_COLUMN in names:
        summary["start_time"] = start_time_summary(connection)

    distribution: list[dict] = []
    by_year: list[dict] = []
    by_source: list[dict] = []
    if severity is not None:
        distribution = severity_distribution(connection, severity, row_count)
        invalid = [row for row in distribution if row["severity"] == "invalid_or_missing"]
        summary["severity_invalid_or_missing"] = invalid[0]["records"] if invalid else 0
        if START_TIME_COLUMN in names:
            by_year = severity_breakdown(connection, f"year({timestamp_sql(START_TIME_COLUMN)})", "year", severity)
        if SOURCE_COLUMN in names:
            group_sql = f"CAST({quote_identifier(SOURCE_COLUMN)} AS VARCHAR)"
            by_source = severity_breakdown(connection, group_sql, "source", severity)
    LOGGER.info("severity summaries finished")

    columns = profile_columns(connection, specs, row_count, batch_size)
    categories = top_categories(connection, names, row_count)
    summary["elapsed_seconds"] = round(time.perf_counter() - started, 1)
    return {
        "summary": summary,
        "columns": columns,
        "severity_distribution": distribution,
        "severity_by_year": by_year,
        "severity_by_source": by_source,
        "top_categories": categories,
    }
