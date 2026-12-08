import logging
import time

import duckdb

from us_accidents.audit import checks
from us_accidents.audit.findings import build_findings, count_by_status, worst_status_by_area
from us_accidents.data.profiling import load_column_specs, profile_source

LOGGER = logging.getLogger("us_accidents")


def timed(label: str, function, *arguments) -> checks.CheckResult:
    started = time.perf_counter()
    result = function(*arguments)
    LOGGER.info("%s finished in %.1fs", label, time.perf_counter() - started)
    return result


def run_audit(connection: duckdb.DuckDBPyConnection, batch_size: int) -> dict:
    started = time.perf_counter()
    profile = profile_source(connection, batch_size)
    specs = load_column_specs(connection)
    names = {spec.name for spec in specs}
    row_count = profile["summary"]["rows"]

    results = {
        "schema": timed("schema check", checks.check_schema, specs),
        "types": timed("type conformance", checks.check_type_conformance, profile["columns"]),
        "duplicates": timed("duplicate check", checks.check_duplicates, connection, specs, names),
        "coordinates": timed("coordinate check", checks.check_coordinates, connection, names),
        "timestamps": timed("timestamp check", checks.check_timestamps, connection, names),
        "numeric_ranges": timed("numeric range check", checks.check_numeric_ranges, connection, specs, row_count),
        "categories": timed("category check", checks.check_categories, connection, names, row_count),
        "text_hygiene": timed("text hygiene check", checks.check_text_hygiene, connection, specs, row_count),
        "coverage": timed("coverage check", checks.check_coverage, connection, names),
        "missing": timed("missing value check", checks.check_missing_groups, connection, specs, profile["columns"]),
    }
    findings = build_findings(profile, results)

    tables: dict[str, list[dict]] = {}
    metrics: list[dict] = []
    for result in results.values():
        tables.update(result.tables)
        for metric, value in result.metrics.items():
            metrics.append({"area": result.area, "metric": metric, "value": value})
    tables["severity_distribution"] = profile["severity_distribution"]

    return {
        "profile_summary": profile["summary"],
        "tables": tables,
        "metrics": metrics,
        "findings": findings,
        "status_counts": count_by_status(findings),
        "area_status": worst_status_by_area(findings),
        "elapsed_seconds": round(time.perf_counter() - started, 1),
    }
