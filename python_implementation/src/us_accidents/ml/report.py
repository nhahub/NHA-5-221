import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from us_accidents.ml import feature_policy as policy
from us_accidents.ml.validation import STATUS_ORDER


def format_cell(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return "" if pd.isna(value) else f"{value:.4f}".rstrip("0").rstrip(".")
    if value is pd.NaT or value is pd.NA:
        return ""
    return str(value).replace("|", "/")


def markdown_table(frame, max_rows=None):
    if frame is None or frame.empty:
        return "_No rows._"
    if max_rows is not None:
        frame = frame.head(max_rows)
    header = "| " + " | ".join(str(column) for column in frame.columns) + " |"
    divider = "| " + " | ".join("---" for _ in frame.columns) + " |"
    lines = [header, divider]
    for row in frame.itertuples(index=False):
        lines.append("| " + " | ".join(format_cell(value) for value in row) + " |")
    return "\n".join(lines)


def feature_policy_table():
    rows = []
    for entry in policy.all_entries():
        row = {
            "column": entry.column,
            "role": entry.role,
            "kind": entry.kind,
            "group": entry.group,
            "reason": entry.reason,
        }
        for feature_set in ("core", "core_plus_missingness", "core_plus_geo_keys"):
            row[f"in_{feature_set}"] = entry.column in policy.feature_columns(feature_set)
        row["in_dataset_file"] = entry.column in policy.dataset_feature_columns()
        rows.append(row)
    return pd.DataFrame(rows)


def relative_text(path, root):
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(path).name


def write_tables(tables, report_directory):
    table_directory = Path(report_directory) / "tables"
    table_directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, frame in tables.items():
        path = table_directory / f"{name}.csv"
        frame.to_csv(path, index=False)
        written.append(path)
    return written


def build_summary(context, tables, checks, status_counts, screen):
    split_rows = tables["split_summary"].to_dict("records")
    for row in split_rows:
        row["first_start"] = str(row["first_start"])
        row["last_start"] = str(row["last_start"])
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input": context["input"],
        "dataset": context["dataset"],
        "records": context["records"],
        "train_end": context["train_end"],
        "validation_end": context["validation_end"],
        "feature_sets": {name: policy.feature_columns(name) for name in list(policy.FEATURE_SET_GROUPS) + [policy.SOURCE_ABLATION_SET]},
        "status_counts": status_counts,
        "splits": split_rows,
        "checks": checks,
        "uncataloged_input_columns": context["uncataloged_columns"],
        "screen_ran": screen is not None,
        "elapsed_seconds": context["elapsed_seconds"],
    }


def build_markdown(context, tables, checks, status_counts, screen):
    attention = [check for check in checks if check["status"] != "pass"]
    attention.sort(key=lambda check: -STATUS_ORDER[check["status"]])
    split_columns = ["split", "records", "first_start", "last_start", "severity_1", "severity_2", "severity_3", "severity_4", "severity_3_4_pct", "same_event_pct"]
    selected = tables["candidate_cutoffs"]
    selected = selected[selected["selected"]]
    selected_columns = ["split", "records", "severity_1", "severity_2", "severity_3", "severity_4", "min_class_records", "classes_below_minimum"]
    unseen = tables["unseen_categories"].sort_values("unseen_row_pct", ascending=False)
    lines = [
        "# ML dataset and split report",
        "",
        f"- Generated (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"- Input: {context['input']}",
        f"- ML dataset: {context['dataset']}",
        f"- Records: {context['records']}",
        f"- Training period: before {context['train_end']}",
        f"- Validation period: {context['train_end']} up to but not including {context['validation_end']}",
        f"- Test period: {context['validation_end']} and later",
        f"- Findings by status: {status_counts}",
        f"- Elapsed seconds: {context['elapsed_seconds']}",
        "",
        "Severity is the reported traffic impact. It is not injury or fatality severity. Records are accidents only, so nothing here predicts whether an accident will occur.",
        "",
        "## Checks needing attention",
        "",
        markdown_table(pd.DataFrame(attention)[["check", "status", "observed", "expected"]] if attention else pd.DataFrame()),
        "",
        "## Split summary",
        "",
        markdown_table(tables["split_summary"][split_columns]),
        "",
        "## Class counts by split and source",
        "",
        markdown_table(tables["class_by_split_source"][["split", "source", "records", "severity_1", "severity_2", "severity_3", "severity_4"]]),
        "",
        "## Selected cutoff against candidate cutoffs",
        "",
        markdown_table(selected[selected_columns]),
        "",
        "All candidate cutoffs are in `tables/candidate_cutoffs.csv`.",
        "",
        "## Source and year proxy screen",
        "",
    ]
    if screen is None:
        lines.append("_Skipped for this run._")
    else:
        flagged = screen[screen["review_reasons"] != ""]
        lines.extend(
            [
                f"Features at or above {0.30} association with Source or Year in the training split: {len(flagged)} of {len(screen)}.",
                "",
                markdown_table(screen.head(15)),
            ]
        )
    lines.extend(
        [
            "",
            "## Test categories never seen in training",
            "",
            markdown_table(unseen[unseen["split"] == "test"][["feature", "non_null_rows", "unseen_rows", "unseen_categories", "unseen_row_pct"]], max_rows=12),
            "",
            "## Files",
            "",
            "- `ml_dataset_summary.json`: machine-readable summary and validation checks",
            "- `validation_checks.csv`: every check with status",
            "- `feature_policy.csv`: role and reason for every column",
            "- `tables/`: coverage, drift and proxy tables",
            "",
        ]
    )
    return "\n".join(lines)


def write_reports(report_directory, context, tables, checks, status_counts, screen):
    report_directory = Path(report_directory)
    report_directory.mkdir(parents=True, exist_ok=True)
    all_tables = dict(tables)
    if screen is not None:
        all_tables["source_proxy_screen"] = screen
    written = write_tables(all_tables, report_directory)
    pd.DataFrame(checks).to_csv(report_directory / "validation_checks.csv", index=False)
    feature_policy_table().to_csv(report_directory / "feature_policy.csv", index=False)
    summary = build_summary(context, tables, checks, status_counts, screen)
    (report_directory / "ml_dataset_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    (report_directory / "ml_dataset_report.md").write_text(build_markdown(context, tables, checks, status_counts, screen), encoding="utf-8")
    return len(written) + 4
