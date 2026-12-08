import logging
import time
from pathlib import Path

import duckdb

from us_accidents.cleaning import expressions, rules
from us_accidents.data.profiling import percentage, quote_identifier
from us_accidents.data.sources import sql_path

LOGGER = logging.getLogger("us_accidents")

WORK_TABLES = (
    "typed",
    "duplicate_candidates",
    "exact_duplicate_rows",
    "conflicting_ids",
    "same_event_keys",
    "row_decisions",
)

SEVERITY_VALUES = (1, 2, 3, 4)


class MissingColumnsError(Exception):
    pass


def fetch_dicts(connection: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cursor = connection.execute(sql)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def source_columns(connection: duckdb.DuckDBPyConnection) -> list[str]:
    return [row[0] for row in connection.execute("DESCRIBE SELECT * FROM source").fetchall()]


def ensure_required_columns(names: set[str]) -> None:
    missing = [name for name in rules.REQUIRED_RAW_COLUMNS if name not in names]
    if missing:
        raise MissingColumnsError("required columns missing from the source: " + ", ".join(missing))


def drop_work_tables(connection: duckdb.DuckDBPyConnection) -> None:
    for table in WORK_TABLES:
        connection.execute(f"DROP TABLE IF EXISTS {table}")
    connection.execute("DROP VIEW IF EXISTS cleaned_output")


def measure_corrections(connection: duckdb.DuckDBPyConnection, names: set[str], row_count: int) -> list[dict]:
    conditions = expressions.correction_conditions(names)
    select_items = [f"count(*) FILTER (WHERE {condition}) AS c{index}" for index, (_, _, condition) in enumerate(conditions)]
    values = connection.execute("SELECT " + ", ".join(select_items) + " FROM source").fetchone()
    rows = []
    for (column, rule, _), records in zip(conditions, values):
        rows.append(
            {
                "column": column,
                "rule": rule,
                "records": records,
                "share_percent": percentage(records, row_count),
            }
        )
    return rows


def build_typed_table(connection: duckdb.DuckDBPyConnection, names: set[str]) -> None:
    started = time.perf_counter()
    connection.execute(expressions.typed_table_sql(names))
    LOGGER.info("typed table built in %.1fs", time.perf_counter() - started)


def build_duplicate_tables(connection: duckdb.DuckDBPyConnection) -> None:
    started = time.perf_counter()
    connection.execute(
        "CREATE TABLE duplicate_candidates AS "
        "SELECT ID FROM typed WHERE ID IS NOT NULL GROUP BY ID HAVING count(*) > 1"
    )
    compared = [
        quote_identifier(row[0])
        for row in connection.execute("DESCRIBE typed").fetchall()
        if row[0] not in ("row_id", "event_key")
    ]
    partition = ", ".join(compared)
    connection.execute(
        "CREATE TABLE exact_duplicate_rows AS "
        "SELECT row_id FROM ("
        f"SELECT row_id, row_number() OVER (PARTITION BY {partition} ORDER BY row_id) AS copy_number "
        "FROM typed WHERE ID IN (SELECT ID FROM duplicate_candidates)"
        ") WHERE copy_number > 1"
    )
    connection.execute(
        "CREATE TABLE conflicting_ids AS "
        "SELECT t.ID FROM typed t LEFT JOIN exact_duplicate_rows d ON d.row_id = t.row_id "
        "WHERE d.row_id IS NULL AND t.ID IN (SELECT ID FROM duplicate_candidates) "
        "GROUP BY t.ID HAVING count(*) > 1"
    )
    connection.execute(
        "CREATE TABLE same_event_keys AS "
        "SELECT event_key FROM typed WHERE Start_Time IS NOT NULL AND Start_Lat IS NOT NULL "
        "GROUP BY event_key HAVING count(DISTINCT ID) > 1"
    )
    LOGGER.info("duplicate tables built in %.1fs", time.perf_counter() - started)


def decision_sql() -> str:
    latitude_low, latitude_high = rules.US_LATITUDE_RANGE
    longitude_low, longitude_high = rules.US_LONGITUDE_RANGE
    return (
        "CREATE TABLE row_decisions AS SELECT t.row_id, t.Severity, "
        "CASE "
        "WHEN t.Severity IS NULL THEN 'invalid_severity' "
        "WHEN t.ID IS NULL THEN 'missing_id' "
        "WHEN t.Start_Time IS NULL THEN 'unparsable_start_time' "
        f"WHEN t.Start_Time < TIMESTAMP '{rules.WINDOW_START}' "
        f"OR t.Start_Time >= TIMESTAMP '{rules.WINDOW_END_EXCLUSIVE}' THEN 'start_time_outside_dataset_window' "
        "WHEN t.Start_Lat IS NULL OR t.Start_Lng IS NULL THEN 'missing_start_coordinates' "
        "WHEN t.Start_Lat NOT BETWEEN -90 AND 90 OR t.Start_Lng NOT BETWEEN -180 AND 180 "
        "OR (t.Start_Lat = 0 AND t.Start_Lng = 0) THEN 'invalid_start_coordinates' "
        f"WHEN t.Start_Lat NOT BETWEEN {latitude_low} AND {latitude_high} "
        f"OR t.Start_Lng NOT BETWEEN {longitude_low} AND {longitude_high} "
        "THEN 'start_coordinates_outside_united_states' "
        "WHEN d.row_id IS NOT NULL THEN 'exact_duplicate_row' "
        "END AS rejection_reason "
        "FROM typed t LEFT JOIN exact_duplicate_rows d ON d.row_id = t.row_id"
    )


def build_row_decisions(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(decision_sql())


def row_accounting(connection: duckdb.DuckDBPyConnection) -> list[dict]:
    total = connection.execute("SELECT count(*) FROM row_decisions").fetchone()[0]
    severity_items = ", ".join(
        f"count(*) FILTER (WHERE Severity = {value}) AS severity_{value}" for value in SEVERITY_VALUES
    )
    grouped = {
        row["rejection_reason"]: row
        for row in fetch_dicts(
            connection,
            f"SELECT rejection_reason, count(*) AS rows_removed, {severity_items} "
            "FROM row_decisions WHERE rejection_reason IS NOT NULL GROUP BY 1",
        )
    }
    accounting = [{"step": "raw_rows", "reason": "", "rows_removed": 0, "rows_remaining": total}]
    remaining = total
    for position, reason in enumerate(rules.REJECTION_ORDER, start=1):
        entry = grouped.get(reason)
        removed = entry["rows_removed"] if entry else 0
        remaining -= removed
        row = {"step": f"filter_{position}", "reason": reason, "rows_removed": removed, "rows_remaining": remaining}
        for value in SEVERITY_VALUES:
            row[f"removed_severity_{value}"] = entry[f"severity_{value}"] if entry else 0
        accounting.append(row)
    return accounting


def severity_before_after(connection: duckdb.DuckDBPyConnection, accounting: list[dict]) -> list[dict]:
    before = dict(
        connection.execute("SELECT coalesce(CAST(Severity AS VARCHAR), 'invalid_or_missing'), count(*) FROM typed GROUP BY 1").fetchall()
    )
    after = dict(
        connection.execute(
            "SELECT CAST(t.Severity AS VARCHAR), count(*) FROM typed t JOIN row_decisions d ON d.row_id = t.row_id "
            "WHERE d.rejection_reason IS NULL GROUP BY 1"
        ).fetchall()
    )
    before_total = sum(before.values())
    after_total = sum(after.values())
    rows = []
    for label in [str(value) for value in SEVERITY_VALUES] + ["invalid_or_missing"]:
        before_count = before.get(label, 0)
        after_count = after.get(label, 0)
        rows.append(
            {
                "severity": label,
                "records_before": before_count,
                "share_before_percent": percentage(before_count, before_total),
                "records_after": after_count,
                "share_after_percent": percentage(after_count, after_total),
                "records_removed": before_count - after_count,
            }
        )
    return rows


def write_parquet(connection: duckdb.DuckDBPyConnection, output_path: Path) -> int:
    started = time.perf_counter()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(output_path.name + ".tmp")
    temporary_path.unlink(missing_ok=True)
    connection.execute(
        f"COPY ({expressions.output_sql()}) TO '{sql_path(temporary_path)}' "
        f"(FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE {rules.ROW_GROUP_SIZE})"
    )
    temporary_path.replace(output_path)
    rows = connection.execute(f"SELECT count(*) FROM read_parquet('{sql_path(output_path)}')").fetchone()[0]
    LOGGER.info("parquet written in %.1fs", time.perf_counter() - started)
    return rows
