from datetime import datetime, timezone
from pathlib import Path

import duckdb

from us_accidents.data.profiling import COLUMN_PROFILE_FIELDS
from us_accidents.reporting import atomic_write_text, markdown_table, write_csv, write_json

SEVERITY_FIELDS = ["severity", "records", "share_percent"]
YEAR_FIELDS = ["year", "severity", "records", "share_of_group_percent"]
SOURCE_FIELDS = ["source", "severity", "records", "share_of_group_percent"]
CATEGORY_FIELDS = ["column", "rank", "value", "records", "share_percent"]
MARKDOWN_COLUMN_FIELDS = [
    "column",
    "kind",
    "null_count",
    "null_pct",
    "unknown_count",
    "blank_count",
    "distinct_approx",
    "minimum",
    "median",
    "maximum",
    "zero_pct",
]
MARKDOWN_CATEGORY_LIMIT = 15


def run_metadata(label: str, path: Path, sample_rows: int | None) -> dict:
    return {
        "dataset": label,
        "path": str(path),
        "mode": "full" if sample_rows is None else "sample",
        "sample_rows": sample_rows,
        "duckdb_version": duckdb.__version__,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def limited_categories(rows: list[dict]) -> list[dict]:
    return [row for row in rows if row["rank"] <= MARKDOWN_CATEGORY_LIMIT]


def build_markdown(profile: dict) -> str:
    metadata = profile["metadata"]
    summary = profile["summary"]
    lines = [
        f"# Profile report: {metadata['dataset']}",
        "",
        f"- Mode: {metadata['mode']}" + (f" (first {metadata['sample_rows']} rows)" if metadata["sample_rows"] else ""),
        f"- Path: {metadata['path']}",
        f"- Generated (UTC): {metadata['generated_at_utc']}",
        f"- DuckDB: {metadata['duckdb_version']}",
        f"- Rows: {summary['rows']}",
        f"- Columns: {summary['columns']}",
        f"- Elapsed seconds: {summary['elapsed_seconds']}",
        f"- Severity invalid or missing: {summary['severity_invalid_or_missing']}",
        f"- ID summary: {summary['id']}",
        f"- Start_Time summary: {summary['start_time']}",
        "",
        "## Severity distribution",
        "",
        markdown_table(profile["severity_distribution"], SEVERITY_FIELDS),
        "",
        "## Severity by year",
        "",
        markdown_table(profile["severity_by_year"], YEAR_FIELDS),
        "",
        "## Severity by source",
        "",
        markdown_table(profile["severity_by_source"], SOURCE_FIELDS),
        "",
        "## Column profile",
        "",
        markdown_table(profile["columns"], MARKDOWN_COLUMN_FIELDS),
        "",
        "## Top categories",
        "",
        markdown_table(limited_categories(profile["top_categories"]), CATEGORY_FIELDS),
        "",
    ]
    return "\n".join(lines)


def write_profile_outputs(
    profile: dict, label: str, path: Path, sample_rows: int | None, output_dir: Path
) -> list[Path]:
    profile["metadata"] = run_metadata(label, path, sample_rows)
    json_payload = {
        "metadata": profile["metadata"],
        "summary": profile["summary"],
        "severity_distribution": profile["severity_distribution"],
    }
    return [
        write_json(output_dir / f"data_profile_{label}.json", json_payload),
        write_csv(output_dir / f"column_profile_{label}.csv", profile["columns"], COLUMN_PROFILE_FIELDS),
        write_csv(
            output_dir / f"severity_distribution_{label}.csv", profile["severity_distribution"], SEVERITY_FIELDS
        ),
        write_csv(output_dir / f"severity_by_year_{label}.csv", profile["severity_by_year"], YEAR_FIELDS),
        write_csv(output_dir / f"severity_by_source_{label}.csv", profile["severity_by_source"], SOURCE_FIELDS),
        write_csv(output_dir / f"top_categories_{label}.csv", profile["top_categories"], CATEGORY_FIELDS),
        atomic_write_text(output_dir / f"profile_report_{label}.md", build_markdown(profile)),
    ]
