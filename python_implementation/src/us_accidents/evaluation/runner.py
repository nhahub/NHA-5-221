import json
import time
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from us_accidents.evaluation import analysis
from us_accidents.evaluation.figures import build_figures
from us_accidents.evaluation.importance import permutation_table
from us_accidents.evaluation.model_card import build_model_card
from us_accidents.evaluation.predictions import score_split
from us_accidents.training.contract import CLASS_LABELS, load_contract, require_file
from us_accidents.training.data import AccidentData
from us_accidents.training.runner import check, log

SPLITS = ("validation", "test")
SCORE_TOLERANCE = 1e-6


@dataclass(frozen=True)
class EvaluationOptions:
    parquet_path: Path
    contract_directory: Path
    comparison_directory: Path
    model_directory: Path
    report_directory: Path
    figure_directory: Path
    card_path: Path
    mode: str
    evaluation_rows: int
    importance_rows: int
    importance_repeats: int
    minimum_state_records: int
    chunk_rows: int
    memory_limit_gib: float
    seed: int


class EvaluationData(AccidentData):
    def select(self, split: str, features: list, extra_condition: str) -> pd.DataFrame:
        wanted = [name for name in features if name != "state_name"]
        frame = super().select(split, wanted if "State" in wanted else [*wanted, "State"], extra_condition)
        frame["state_name"] = frame["State"]
        return frame


def load_run(model_directory: Path) -> tuple:
    remedy = "Run python -m us_accidents.training first."
    run_path = require_file(model_directory / "selected_model.json", remedy)
    run = json.loads(run_path.read_text(encoding="utf-8"))
    model_path = require_file(model_directory / f"{run['selected_model']}.joblib", remedy)
    return run, joblib.load(model_path)


def recorded_scores(comparison_directory: Path, model: str) -> dict:
    path = require_file(comparison_directory / "group_metrics.csv", "Run python -m us_accidents.training first.")
    table = pd.read_csv(path)
    chosen = table[(table["model"] == model) & (table["group"] == "all")]
    return dict(zip(chosen["split"], chosen["macro_f1"]))


def training_priors(split_counts: dict) -> np.ndarray:
    counts = np.array([split_counts["train"][label] for label in CLASS_LABELS], dtype="float64")
    return counts / counts.sum()


def majority_accuracy(split_counts: dict) -> dict:
    majority = max(CLASS_LABELS, key=lambda label: split_counts["train"][label])
    return {split: split_counts[split][majority] / split_counts[split]["records"] for split in SPLITS}


def build_tables(scored: pd.DataFrame, priors: np.ndarray, minimum_state_records: int) -> dict:
    tables = {}
    tables["split_metrics"], tables["split_class_metrics"] = analysis.group_tables(scored, ["split"])
    tables["source_metrics"], tables["source_class_metrics"] = analysis.group_tables(scored, ["split", "source"])
    tables["quarter_metrics"], tables["quarter_class_metrics"] = analysis.group_tables(scored, ["quarter"])
    tables["quarter_source_metrics"], tables["quarter_source_class_metrics"] = analysis.group_tables(scored, ["quarter", "source"])
    tables["quarter_shares"] = analysis.share_table(scored, ["quarter"])
    tables["source_shares"] = analysis.share_table(scored, ["split", "source"])
    tables["errors_by_source"] = analysis.error_table(scored)
    tables["probability_scores"], tables["average_precision"] = analysis.probability_tables(scored, priors)
    tables["calibration"] = analysis.calibration_table(scored)
    tables["state_metrics"] = analysis.state_table(scored, minimum_state_records)
    deduplicated = scored[~scored["same_event"]]
    tables["deduplicated_metrics"], tables["deduplicated_class_metrics"] = analysis.group_tables(deduplicated, ["split"])
    return tables


def run_evaluation(options: EvaluationOptions) -> dict:
    started = time.perf_counter()
    require_file(options.parquet_path, "Run python -m us_accidents.cli clean first.")
    contract = load_contract(options.contract_directory)
    run, pipeline = load_run(options.model_directory)
    features = run["features"]
    recorded = recorded_scores(options.comparison_directory, run["selected_model"])
    data = EvaluationData(options.parquet_path, contract, options.memory_limit_gib)
    try:
        parts, samples = [], {}
        for split in SPLITS:
            log(f"scoring {run['selected_model']} on {split}")
            parts.append(score_split(data, pipeline, features, split, options.evaluation_rows, options.chunk_rows, options.seed))
            samples[split] = data.sample(split, features, options.importance_rows, options.seed)
    finally:
        data.close()
    scored = pd.concat(parts, ignore_index=True)
    scored = scored.astype({"split": "category", "source": "category", "state": "category", "quarter": "category"})
    log("building tables")
    tables = build_tables(scored, training_priors(contract.split_counts), options.minimum_state_records)
    importance = []
    for split in SPLITS:
        log(f"permutation importance on {split}, {len(samples[split])} rows")
        importance.append(permutation_table(pipeline, samples[split], features, split, options.importance_repeats, options.seed))
    tables["permutation_importance"] = pd.concat(importance, ignore_index=True)

    observed = dict(zip(tables["split_metrics"]["split"], tables["split_metrics"]["macro_f1"]))
    if options.evaluation_rows <= 0:
        differences = {split: abs(observed[split] - recorded[split]) for split in SPLITS}
        matched = all(value <= SCORE_TOLERANCE for value in differences.values())
        checks = [check("scores_match_training_run", matched, differences, "fail")]
    else:
        checks = [check("scores_match_training_run", False, "not compared on a sample", "info")]
    sizes = {split: int((scored["split"] == split).sum()) for split in SPLITS}
    expected = {split: contract.split_counts[split]["records"] for split in SPLITS}
    full = options.evaluation_rows <= 0
    checks.append(check("all_rows_scored", sizes == expected, sizes, "fail" if full else "info"))
    unseen = [
        f"{row.split} class {row.severity}" for row in tables["split_class_metrics"].itertuples()
        if row.support > 0 and row.predicted == 0
    ]
    checks.append(check("every_class_is_predicted", not unseen, unseen or "all classes", "warn"))
    tables["validation_checks"] = pd.DataFrame(checks)

    options.report_directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, table in tables.items():
        path = options.report_directory / f"{name}.csv"
        table.to_csv(path, index=False)
        written.append(path)
    log("drawing figures")
    written += build_figures(options.figure_directory, scored, tables)
    card = build_model_card(
        {
            "run": run,
            "tables": tables,
            "mode": options.mode,
            "split_counts": contract.split_counts,
            "train_end": contract.train_end,
            "validation_end": contract.validation_end,
            "majority_accuracy": majority_accuracy(contract.split_counts),
        }
    )
    for path in (options.card_path, options.report_directory / "model_card.md"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(card, encoding="utf-8")
        written.append(path)
    status_counts = {status: sum(item["status"] == status for item in checks) for status in ("pass", "info", "warn", "fail")}
    summary = {
        "mode": options.mode,
        "selected_model": run["selected_model"],
        "status_counts": status_counts,
        "elapsed_seconds": round(time.perf_counter() - started, 1),
    }
    summary_path = options.report_directory / "evaluation_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {"summary": summary, "checks": checks, "files": [*written, summary_path]}
