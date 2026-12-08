from us_accidents.audit.checks import CheckResult
from us_accidents.data.schema import MISSING_WARNING_PERCENT, ZERO_DISTANCE_WARNING_PERCENT

STATUS_ORDER = {"fail": 0, "warn": 1, "info": 2, "pass": 3}
EXPECTED_SEVERITY_CLASSES = {"1", "2", "3", "4"}
MINORITY_CLASS_SHARE_PERCENT = 1.0


class FindingCollector:
    def __init__(self) -> None:
        self.findings: list[dict] = []

    def add(self, area: str, status: str, subject: str, metric: str, value, detail: str = "") -> None:
        self.findings.append(
            {
                "id": f"F{len(self.findings) + 1:03d}",
                "area": area,
                "status": status,
                "subject": subject,
                "metric": metric,
                "value": value,
                "detail": detail,
            }
        )

    def add_count(self, area: str, subject: str, metric: str, count, bad_status: str, detail: str = "") -> None:
        if count is None:
            return
        status = bad_status if count > 0 else "pass"
        self.add(area, status, subject, metric, count, detail if count > 0 else "")


def severity_findings(collector: FindingCollector, profile: dict) -> None:
    summary = profile["summary"]
    distribution = profile["severity_distribution"]
    if summary["severity_invalid_or_missing"] is None:
        collector.add("severity", "fail", "Severity", "column_present", False, "Severity column is not present")
        return
    collector.add_count(
        "severity", "Severity", "invalid_or_missing_rows", summary["severity_invalid_or_missing"], "fail",
        "Severity is not one of 1, 2, 3, 4",
    )
    present = {row["severity"] for row in distribution}
    missing_classes = sorted(EXPECTED_SEVERITY_CLASSES - present)
    collector.add(
        "severity", "fail" if missing_classes else "pass", "Severity", "missing_classes", missing_classes or [],
        "Classes absent from the data" if missing_classes else "",
    )
    shares = [row["share_percent"] for row in distribution if row["severity"] in EXPECTED_SEVERITY_CLASSES]
    if shares and min(shares) < MINORITY_CLASS_SHARE_PERCENT:
        collector.add(
            "severity", "info", "Severity", "smallest_class_share_percent", min(shares),
            "Strong class imbalance; metrics must be class-wise",
        )
    identifier = summary["id"]
    if identifier.get("present"):
        collector.add_count("identifiers", "ID", "null_ids", identifier["null_count"], "fail")


def schema_findings(collector: FindingCollector, results: dict[str, CheckResult]) -> None:
    metrics = results["schema"].metrics
    missing = metrics["missing_expected_columns"]
    collector.add(
        "schema", "fail" if missing else "pass", "columns", "missing_expected_columns", missing,
        "Expected raw columns are absent" if missing else "",
    )
    extra = metrics["unexpected_columns"]
    collector.add("schema", "info" if extra else "pass", "columns", "unexpected_columns", extra)
    for row in results["types"].tables["type_conformance"]:
        collector.add_count(
            "types", row["column"], "non_conforming_values", row["non_conforming_count"], "fail",
            f"Values do not parse as the expected {row['kind']}",
        )


def duplicate_findings(collector: FindingCollector, results: dict[str, CheckResult]) -> None:
    metrics = results["duplicates"].metrics
    if "identical_duplicate_groups" not in metrics:
        return
    collector.add_count(
        "duplicates", "ID", "identical_duplicate_groups", metrics["identical_duplicate_groups"], "warn",
        "Same ID, identical content",
    )
    collector.add_count(
        "duplicates", "ID", "conflicting_duplicate_groups", metrics["conflicting_duplicate_groups"], "fail",
        "Same ID with different content; an authoritative-record rule is required",
    )
    if "same_event_groups" in metrics:
        collector.add_count(
            "duplicates", "event key", "same_event_groups", metrics["same_event_groups"], "warn",
            f"Rows sharing {metrics['same_event_key_columns']} under different IDs",
        )


def coordinate_findings(collector: FindingCollector, results: dict[str, CheckResult]) -> None:
    for row in results["coordinates"].tables.get("coordinate_checks", []):
        subject = f"{row['coordinate']} coordinates"
        if row["coordinate"] == "Start":
            collector.add_count("coordinates", subject, "null_rows", row["null_count"], "fail")
        else:
            collector.add("coordinates", "info", subject, "null_rows", row["null_count"], f"{row['null_pct']}% of rows")
        collector.add_count("coordinates", subject, "invalid_range_rows", row["invalid_range_count"], "fail")
        collector.add_count("coordinates", subject, "zero_pair_rows", row["zero_pair_count"], "warn")
        collector.add_count(
            "coordinates", subject, "outside_united_states_box_rows", row["outside_united_states_box_count"], "warn",
            "Valid coordinates outside the broad United States bounding box",
        )


def timestamp_findings(collector: FindingCollector, results: dict[str, CheckResult]) -> None:
    metrics = results["timestamps"].metrics
    rules = [
        ("end_before_start", "warn", "End_Time earlier than Start_Time"),
        ("duration_over_7_days", "warn", "Duration longer than 7 days"),
        ("start_outside_expected_window", "warn", "Start_Time outside 2016-2023"),
        ("end_equals_start", "info", "End_Time equal to Start_Time"),
        ("weather_after_start", "info", "Weather_Timestamp later than Start_Time"),
        ("weather_more_than_1_day_from_start", "info", "Weather observation more than one day from Start_Time"),
    ]
    for metric, bad_status, detail in rules:
        if metric not in metrics:
            continue
        if bad_status == "info":
            collector.add("timestamps", "info" if metrics[metric] else "pass", "timestamps", metric, metrics[metric], detail)
        else:
            collector.add_count("timestamps", "timestamps", metric, metrics[metric], bad_status, detail)


def numeric_findings(collector: FindingCollector, results: dict[str, CheckResult]) -> None:
    for row in results["numeric_ranges"].tables.get("numeric_rules", []):
        detail = f"Rule range [{row['rule_min']}, {row['rule_max']}] is a review threshold, not a deletion rule"
        collector.add_count("numeric_ranges", row["column"], "below_rule_minimum", row["below_min"], "warn", detail)
        collector.add_count("numeric_ranges", row["column"], "above_rule_maximum", row["above_max"], "warn", detail)
    percent = results["numeric_ranges"].metrics.get("zero_distance_pct")
    if percent is not None:
        status = "warn" if percent >= ZERO_DISTANCE_WARNING_PERCENT else "info"
        collector.add(
            "numeric_ranges", status, "Distance(mi)", "zero_distance_pct", percent,
            "Zero may be valid, a placeholder or a source convention; compare by source and year",
        )


def missing_findings(collector: FindingCollector, results: dict[str, CheckResult]) -> None:
    for row in results["missing"].tables["missing_values"]:
        if not row["missing_total"]:
            continue
        status = "warn" if (row["missing_pct"] or 0) >= MISSING_WARNING_PERCENT else "info"
        collector.add(
            "missing", status, row["column"], "missing_pct", row["missing_pct"],
            f"{row['missing_total']} rows: null {row['null_count']}, blank {row['blank_count']}, "
            f"unknown {row['unknown_count']}, sentinel {row['sentinel_count']}",
        )


def category_findings(collector: FindingCollector, results: dict[str, CheckResult]) -> None:
    metrics = results["categories"].metrics
    for key, value in metrics.items():
        if key.endswith("_normalization_variant_groups"):
            collector.add_count(
                "categories", key.removesuffix("_normalization_variant_groups"), "normalization_variant_groups",
                value, "warn", "Values that differ only by case or whitespace",
            )
    if "rare_category_values" in metrics:
        collector.add(
            "categories", "info" if metrics["rare_category_values"] else "pass", "categorical columns",
            "rare_category_values", metrics["rare_category_values"], "Values with fewer than 100 records",
        )
    state_patterns = [
        row for row in results["categories"].tables.get("format_patterns", [])
        if row["column"] == "State" and row["pattern"] != "aa"
    ]
    if results["categories"].tables.get("format_patterns"):
        collector.add(
            "categories", "warn" if state_patterns else "pass", "State", "non_two_letter_patterns",
            len(state_patterns),
        )
    for row in results["text_hygiene"].tables.get("text_hygiene", []):
        collector.add_count("text_hygiene", row["column"], "padded_values", row["padded_count"], "warn")
        if row["non_ascii_count"]:
            collector.add("text_hygiene", "info", row["column"], "non_ascii_values", row["non_ascii_count"])


def build_findings(profile: dict, results: dict[str, CheckResult]) -> list[dict]:
    collector = FindingCollector()
    schema_findings(collector, results)
    severity_findings(collector, profile)
    duplicate_findings(collector, results)
    coordinate_findings(collector, results)
    timestamp_findings(collector, results)
    numeric_findings(collector, results)
    missing_findings(collector, results)
    category_findings(collector, results)
    return collector.findings


def worst_status_by_area(findings: list[dict]) -> dict[str, str]:
    worst: dict[str, str] = {}
    for finding in findings:
        current = worst.get(finding["area"])
        if current is None or STATUS_ORDER[finding["status"]] < STATUS_ORDER[current]:
            worst[finding["area"]] = finding["status"]
    return worst


def count_by_status(findings: list[dict]) -> dict[str, int]:
    counts = {status: 0 for status in STATUS_ORDER}
    for finding in findings:
        counts[finding["status"]] += 1
    return counts
