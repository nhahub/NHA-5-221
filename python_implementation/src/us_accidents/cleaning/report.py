from datetime import datetime, timezone
from pathlib import Path

from us_accidents.reporting import markdown_table, write_csv, write_json, atomic_write_text

TABLE_FILES = {
    "row_accounting": ["step", "reason", "rows_removed", "rows_remaining", "removed_severity_1", "removed_severity_2", "removed_severity_3", "removed_severity_4"],
    "severity_before_after": ["severity", "records_before", "share_before_percent", "records_after", "share_after_percent", "records_removed"],
    "value_corrections": ["column", "rule", "records", "share_percent"],
    "validation": ["check", "status", "observed", "expected", "detail"],
    "missing_after_cleaning": ["column", "null_count", "null_pct"],
    "boolean_state_counts": ["column_name", "true_count", "false_count", "unknown_null_count"],
    "flag_counts": ["flag", "records", "share_percent"],
    "weather_condition_mapping": ["weather_condition", "weather_bucket", "records"],
    "weather_bucket_distribution": ["weather_bucket", "records", "share_percent"],
    "wind_direction_mapping": ["cleaned_raw_value", "normalized_code", "bucket", "records"],
    "wind_bucket_distribution": ["wind_bucket", "records", "share_percent"],
    "output_schema": ["column", "type"],
}

FILE_NAMES = {
    "validation": "feature_validation.csv",
}


def file_name(table: str) -> str:
    return FILE_NAMES.get(table, f"{table}.csv")


def build_markdown(result: dict, raw_path: Path, output_path: Path, sample_rows: int | None) -> str:
    metadata = result["metadata"]
    failed = [check for check in result["validation"] if check["status"] == "fail"]
    mode = "sample" if sample_rows is not None else "full"
    applied = [row for row in result["value_corrections"] if row["records"]]
    lines = [
        "# Cleaning and feature engineering report",
        "",
        f"- Generated (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"- Mode: {mode}" + (f" (first {sample_rows} rows)" if sample_rows is not None else ""),
        f"- Raw file: {raw_path}",
        f"- Processed file: {output_path}",
        f"- Raw rows: {metadata['raw_rows']}",
        f"- Rows kept: {metadata['rows_kept']}",
        f"- Rows removed: {metadata['rows_removed']}",
        f"- Raw columns: {metadata['raw_columns']}; output columns: {metadata['output_columns']}",
        f"- Duplicate ID values: {metadata['duplicate_id_values']}; exact duplicate rows removed: {metadata['exact_duplicate_rows_found']}; "
        f"IDs still conflicting after de-duplication (kept and flagged): {metadata['conflicting_duplicate_id_values']}",
        f"- Event keys shared by different IDs (kept and flagged): {metadata['same_event_keys_across_ids']}",
        f"- Validation: {result['validation_status_counts']['pass']} passed, {result['validation_status_counts']['fail']} failed",
        f"- Elapsed seconds: {metadata['elapsed_seconds']}",
        "",
    ]
    if metadata["missing_raw_columns"]:
        lines += ["## Columns absent from the source", "", ", ".join(metadata["missing_raw_columns"]), ""]
    lines += ["## Failed validation checks", ""]
    lines.append(markdown_table(failed, TABLE_FILES["validation"]) if failed else "None.")
    lines += ["", "## Row accounting", "", markdown_table(result["row_accounting"], TABLE_FILES["row_accounting"])]
    lines += ["", "## Severity before and after", "", markdown_table(result["severity_before_after"], TABLE_FILES["severity_before_after"])]
    lines += ["", "## Value corrections applied", "", markdown_table(applied, TABLE_FILES["value_corrections"])]
    lines += ["", "## Flags", "", markdown_table(result["flag_counts"], TABLE_FILES["flag_counts"])]
    lines += ["", "## Weather bucket distribution", "", markdown_table(result["weather_bucket_distribution"], TABLE_FILES["weather_bucket_distribution"])]
    lines += ["", "## Wind direction bucket distribution", "", markdown_table(result["wind_bucket_distribution"], TABLE_FILES["wind_bucket_distribution"])]
    lines += ["", "## Wind direction mapping", "", markdown_table(result["wind_direction_mapping"], TABLE_FILES["wind_direction_mapping"])]
    other_conditions = [row for row in result["weather_condition_mapping"] if row["weather_bucket"] == "Other"][:40]
    lines += ["", "## Weather conditions in the Other bucket (top 40)", "", markdown_table(other_conditions, TABLE_FILES["weather_condition_mapping"])]
    missing = sorted(result["missing_after_cleaning"], key=lambda row: row["null_count"], reverse=True)
    lines += ["", "## Columns with the most nulls after cleaning (top 25)", "", markdown_table(missing[:25], TABLE_FILES["missing_after_cleaning"])]
    lines += ["", "## Validation results", "", markdown_table(result["validation"], TABLE_FILES["validation"]), ""]
    return "\n".join(lines)


def write_cleaning_outputs(result: dict, raw_path: Path, output_path: Path, sample_rows: int | None, directory: Path) -> list[Path]:
    written: list[Path] = []
    for table, fields in TABLE_FILES.items():
        written.append(write_csv(directory / file_name(table), result[table], fields))
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "sample" if sample_rows is not None else "full",
        "sample_rows": sample_rows,
        "raw_file": str(raw_path),
        "processed_file": str(output_path),
        "metadata": result["metadata"],
        "validation_status_counts": result["validation_status_counts"],
        "failed_checks": [check["check"] for check in result["validation"] if check["status"] == "fail"],
        "row_accounting": result["row_accounting"],
    }
    written.append(write_json(directory / "cleaning_summary.json", summary))
    written.append(atomic_write_text(directory / "cleaning_report.md", build_markdown(result, raw_path, output_path, sample_rows)))
    return written
