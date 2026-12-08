import json
from pathlib import Path

import pandas as pd

from us_accidents.training.contract import CLASS_LABELS
from us_accidents.training.evaluation import DEDUPLICATED_GROUP, OVERALL_GROUP
from us_accidents.training.metrics import class_scores, summary_scores

REPORT_GROUPS = (OVERALL_GROUP, DEDUPLICATED_GROUP)


def metric_rows(model: str, split: str, evaluation) -> tuple:
    group_rows, class_rows, matrix_rows = [], [], []
    for group, matrix in sorted(evaluation.matrices.items()):
        key = {"model": model, "split": split, "group": group}
        group_rows.append({**key, **summary_scores(matrix)})
        class_rows.extend({**key, **row} for row in class_scores(matrix))
        for index, label in enumerate(CLASS_LABELS):
            counts = {f"predicted_{other}": int(matrix[index, column]) for column, other in enumerate(CLASS_LABELS)}
            matrix_rows.append({**key, "actual": label, **counts})
    return group_rows, class_rows, matrix_rows


def format_value(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "n/a"
    if isinstance(value, float):
        return f"{value:.4f}"
    return str(value)


def markdown_table(rows: list, columns: list) -> str:
    lines = ["| " + " | ".join(columns) + " |", "|" + "|".join(" --- " for _ in columns) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(format_value(row.get(column)) for column in columns) + " |")
    return "\n".join(lines)


def build_markdown(run: dict, comparison: list, group_rows: list, class_rows: list, checks: list) -> str:
    selected = run["selected_model"]
    score_columns = ["records", "classes_present", "macro_f1", "weighted_f1", "balanced_accuracy", "accuracy"]
    comparison_columns = [
        "model", "feature_set", "class_weight", "train_rows", "eligible", "macro_f1",
        "balanced_accuracy", "weighted_f1", "accuracy", "fit_seconds", "predict_seconds",
    ]
    sections = [
        "# Model comparison report",
        f"- Mode: {run['mode']}\n- Selected model: {selected}\n- Selection rule: {run['selection_rule']}\n"
        f"- Validation rows: {run['validation_rows']}\n- Test rows: {run['test_rows']}\n"
        f"- Elapsed seconds: {run['elapsed_seconds']}",
        "Severity is the reported traffic impact. It is not injury or fatality severity. "
        "Test results are reported only for the baseline and the selected model.",
        "## Validation comparison",
        markdown_table(comparison, comparison_columns),
    ]
    for split in ("validation", "test"):
        chosen = [row for row in group_rows if row["model"] == selected and row["split"] == split]
        sections.append(f"## Selected model on {split}, by group")
        sections.append(markdown_table(chosen, ["group", *score_columns]))
        per_class = [
            row for row in class_rows
            if row["model"] == selected and row["split"] == split and row["group"] in REPORT_GROUPS
        ]
        sections.append(f"## Selected model on {split}, by class")
        sections.append(markdown_table(per_class, ["group", "severity", "support", "predicted", "precision", "recall", "f1"]))
    baseline = [row for row in group_rows if row["model"] != selected and row["split"] == "test" and row["group"] == OVERALL_GROUP]
    sections.append("## Baseline on test")
    sections.append(markdown_table(baseline, ["model", *score_columns]))
    sections.append("## Checks")
    sections.append(markdown_table(checks, ["check", "status", "observed"]))
    return "\n\n".join(sections) + "\n"


def write_reports(directory: Path, run: dict, tables: dict) -> list:
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, rows in tables.items():
        path = directory / f"{name}.csv"
        pd.DataFrame(rows).to_csv(path, index=False)
        written.append(path)
    summary_path = directory / "run_summary.json"
    summary_path.write_text(json.dumps(run, indent=2), encoding="utf-8")
    report_path = directory / "model_comparison_report.md"
    report_path.write_text(
        build_markdown(run, tables["comparison"], tables["group_metrics"], tables["class_metrics"], tables["validation_checks"]),
        encoding="utf-8",
    )
    return [*written, summary_path, report_path]
