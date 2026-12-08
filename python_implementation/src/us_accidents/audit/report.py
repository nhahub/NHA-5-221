from pathlib import Path

from us_accidents.audit.findings import STATUS_ORDER
from us_accidents.data.profile_report import run_metadata
from us_accidents.reporting import atomic_write_text, markdown_table, write_csv, write_json

FINDING_FIELDS = ["id", "area", "status", "subject", "metric", "value", "detail"]
METRIC_FIELDS = ["area", "metric", "value"]
MAXIMUM_MARKDOWN_FINDINGS = 150
MARKDOWN_MISSING_ROWS = 30
MARKDOWN_VARIANT_ROWS = 20
MARKDOWN_TABLES = [
    ("Severity distribution", "severity_distribution"),
    ("Duplicate ID differences by column", "duplicate_column_differences"),
    ("Coordinate checks", "coordinate_checks"),
    ("Numeric rule checks", "numeric_rules"),
    ("Zero distance by source", "zero_distance_by_source"),
    ("Zero distance by year", "zero_distance_by_year"),
    ("Coverage by source", "coverage_by_source"),
    ("Records by year and source", "records_by_year_source"),
    ("Text hygiene", "text_hygiene"),
]


def table_columns(rows: list[dict]) -> list[str]:
    return list(rows[0].keys())


def sorted_findings(findings: list[dict]) -> list[dict]:
    return sorted(findings, key=lambda finding: (STATUS_ORDER[finding["status"]], finding["id"]))


def metrics_for_area(metrics: list[dict], area: str) -> list[dict]:
    return [metric for metric in metrics if metric["area"] == area]


def build_markdown(audit: dict, metadata: dict) -> str:
    tables = audit["tables"]
    attention = [finding for finding in sorted_findings(audit["findings"]) if finding["status"] in ("fail", "warn")]
    summary = audit["profile_summary"]
    lines = [
        f"# Data quality audit: {metadata['dataset']}",
        "",
        f"- Mode: {metadata['mode']}" + (f" (first {metadata['sample_rows']} rows)" if metadata["sample_rows"] else ""),
        f"- Path: {metadata['path']}",
        f"- Generated (UTC): {metadata['generated_at_utc']}",
        f"- DuckDB: {metadata['duckdb_version']}",
        f"- Rows: {summary['rows']}",
        f"- Columns: {summary['columns']}",
        f"- Elapsed seconds: {audit['elapsed_seconds']}",
        f"- Findings by status: {audit['status_counts']}",
        f"- Worst status by area: {audit['area_status']}",
        "",
        "## Findings requiring attention",
        "",
        markdown_table(attention[:MAXIMUM_MARKDOWN_FINDINGS], FINDING_FIELDS),
        "",
    ]
    if len(attention) > MAXIMUM_MARKDOWN_FINDINGS:
        lines += [f"_{len(attention) - MAXIMUM_MARKDOWN_FINDINGS} more in audit_findings.csv._", ""]
    for area, title in (("duplicates", "Duplicate metrics"), ("timestamps", "Timestamp metrics"), ("coordinates", "Coordinate metrics"), ("schema", "Schema metrics")):
        lines += [f"## {title}", "", markdown_table(metrics_for_area(audit["metrics"], area), METRIC_FIELDS), ""]
    missing = tables.get("missing_values", [])[:MARKDOWN_MISSING_ROWS]
    lines += [
        "## Missing values (highest first)",
        "",
        markdown_table(
            missing,
            ["column", "kind", "null_count", "blank_count", "unknown_count", "sentinel_count", "other_count", "missing_pct"],
        ),
        "",
    ]
    for title, name in MARKDOWN_TABLES:
        rows = tables.get(name, [])
        if rows:
            lines += [f"## {title}", "", markdown_table(rows, table_columns(rows)), ""]
    variants = tables.get("normalization_variants", [])[:MARKDOWN_VARIANT_ROWS]
    if variants:
        lines += ["## Normalization variants (largest first)", "", markdown_table(variants, table_columns(variants)), ""]
    lines += ["## Extreme values", "", markdown_table(tables.get("extreme_values", []), ["column", "direction", "rank", "value", "records"]), ""]
    return "\n".join(lines)


def write_audit_outputs(audit: dict, label: str, path: Path, sample_rows: int | None, output_dir: Path) -> list[Path]:
    metadata = run_metadata(label, path, sample_rows)
    written: list[Path] = []
    for name, rows in audit["tables"].items():
        if rows:
            written.append(write_csv(output_dir / f"{name}.csv", rows, table_columns(rows)))
    written.append(write_csv(output_dir / "audit_findings.csv", sorted_findings(audit["findings"]), FINDING_FIELDS))
    written.append(write_csv(output_dir / "quality_metrics.csv", audit["metrics"], METRIC_FIELDS))
    validation_summary = {
        "metadata": metadata,
        "rows": audit["profile_summary"]["rows"],
        "columns": audit["profile_summary"]["columns"],
        "status_counts": audit["status_counts"],
        "area_status": audit["area_status"],
        "failed_checks": [
            {key: finding[key] for key in ("id", "area", "subject", "metric", "value")}
            for finding in sorted_findings(audit["findings"])
            if finding["status"] == "fail"
        ],
        "elapsed_seconds": audit["elapsed_seconds"],
    }
    written.append(write_json(output_dir / "validation_summary.json", validation_summary))
    written.append(atomic_write_text(output_dir / "data_quality_audit.md", build_markdown(audit, metadata)))
    return written
