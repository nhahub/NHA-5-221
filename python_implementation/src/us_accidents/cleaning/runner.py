import logging
import time
from pathlib import Path

import duckdb

from us_accidents.cleaning import expressions, rules, stages, validation

LOGGER = logging.getLogger("us_accidents")


def wind_direction_mapping(connection: duckdb.DuckDBPyConnection, names: set[str]) -> list[dict]:
    cleaned = expressions.wind_cleaned(names)
    rows = connection.execute(f"SELECT {cleaned} AS value, count(*) AS records FROM source GROUP BY 1 ORDER BY 2 DESC, 1").fetchall()
    mapping = []
    for value, records in rows:
        normalized = rules.WIND_NORMALIZATION.get(value.upper()) if value is not None else None
        bucket = rules.WIND_BUCKETS.get(normalized, rules.UNAVAILABLE_BUCKET) if normalized else rules.UNAVAILABLE_BUCKET
        mapping.append(
            {
                "cleaned_raw_value": "<missing or placeholder>" if value is None else value,
                "normalized_code": normalized,
                "bucket": bucket,
                "records": records,
            }
        )
    return mapping


def run_cleaning(connection: duckdb.DuckDBPyConnection, output_path: Path) -> dict:
    started = time.perf_counter()
    columns = stages.source_columns(connection)
    names = set(columns)
    stages.ensure_required_columns(names)
    missing_raw_columns = [name for name in rules.REQUIRED_RAW_COLUMNS + tuple(rules.BOOLEAN_COLUMNS) if name not in names]
    raw_rows = connection.execute("SELECT count(*) FROM source").fetchone()[0]
    LOGGER.info("raw rows: %d", raw_rows)

    stages.drop_work_tables(connection)
    try:
        corrections = stages.measure_corrections(connection, names, raw_rows)
        wind_mapping = wind_direction_mapping(connection, names)
        stages.build_typed_table(connection, names)
        stages.build_duplicate_tables(connection)
        stages.build_row_decisions(connection)
        accounting = stages.row_accounting(connection)
        severity_table = stages.severity_before_after(connection, accounting)
        expected_rows = accounting[-1]["rows_remaining"]
        written_rows = stages.write_parquet(connection, output_path)
        checks = validation.run_validation(connection, output_path, expected_rows)
        result = {
            "metadata": {
                "raw_rows": raw_rows,
                "rows_kept": written_rows,
                "rows_removed": raw_rows - written_rows,
                "raw_columns": len(columns),
                "output_columns": len(validation.output_schema(connection)),
                "missing_raw_columns": missing_raw_columns,
                "duplicate_id_values": connection.execute("SELECT count(*) FROM duplicate_candidates").fetchone()[0],
                "exact_duplicate_rows_found": connection.execute("SELECT count(*) FROM exact_duplicate_rows").fetchone()[0],
                "conflicting_duplicate_id_values": connection.execute("SELECT count(*) FROM conflicting_ids").fetchone()[0],
                "same_event_keys_across_ids": connection.execute("SELECT count(*) FROM same_event_keys").fetchone()[0],
            },
            "row_accounting": accounting,
            "severity_before_after": severity_table,
            "value_corrections": corrections,
            "validation": checks,
            "missing_after_cleaning": validation.missing_after_cleaning(connection),
            "boolean_state_counts": validation.boolean_state_counts(connection),
            "flag_counts": validation.flag_counts(connection),
            "weather_condition_mapping": validation.weather_condition_mapping(connection),
            "weather_bucket_distribution": validation.weather_bucket_distribution(connection),
            "wind_direction_mapping": wind_mapping,
            "wind_bucket_distribution": validation.wind_bucket_distribution(connection),
            "output_schema": validation.output_schema(connection),
        }
    finally:
        stages.drop_work_tables(connection)
    result["metadata"]["elapsed_seconds"] = round(time.perf_counter() - started, 1)
    result["validation_status_counts"] = {
        status: sum(1 for check in result["validation"] if check["status"] == status) for status in ("pass", "fail")
    }
    return result
