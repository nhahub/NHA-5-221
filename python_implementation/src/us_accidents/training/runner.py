import gc
import json
import platform
import time
import warnings
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.exceptions import ConvergenceWarning

from us_accidents.training.contract import (
    CLASS_LABELS,
    SPLIT_NAMES,
    TrainingInputError,
    forbidden_in,
    load_contract,
    require_file,
)
from us_accidents.training.data import AccidentData
from us_accidents.training.evaluation import OVERALL_GROUP, evaluate
from us_accidents.training.metrics import summary_scores
from us_accidents.training.models import BASELINE_NAME, EXPERIMENTS, build_pipeline
from us_accidents.training.report import metric_rows, write_reports

SELECTION_RULE = "highest validation macro F1 among eligible models, then highest balanced accuracy"
RELOAD_CHECK_ROWS = 2000


@dataclass(frozen=True)
class TrainingOptions:
    parquet_path: Path
    contract_directory: Path
    report_directory: Path
    model_directory: Path
    mode: str
    train_rows: int
    linear_rows: int
    forest_rows: int
    evaluation_rows: int
    chunk_rows: int
    memory_limit_gib: float
    seed: int
    model_names: tuple


def log(message: str) -> None:
    print(f"{datetime.now():%H:%M:%S} {message}", flush=True)


def check(name: str, passed: bool, observed, failure_status: str = "fail") -> dict:
    return {"check": name, "status": "pass" if passed else failure_status, "observed": str(observed)}


def chosen_experiments(names: tuple) -> list:
    if not names:
        return list(EXPERIMENTS)
    known = {experiment.name for experiment in EXPERIMENTS}
    unknown = sorted(set(names) - known)
    if unknown:
        raise TrainingInputError(f"Unknown model names: {', '.join(unknown)}")
    wanted = set(names) | {BASELINE_NAME}
    return [experiment for experiment in EXPERIMENTS if experiment.name in wanted]


def fit_experiment(data, experiment, features: list, options: TrainingOptions) -> tuple:
    row_limit = {"main": options.train_rows, "linear": options.linear_rows, "forest": options.forest_rows}
    frame = data.sample("train", features, row_limit[experiment.row_group], options.seed)
    target = frame["Severity"].to_numpy()
    missing = sorted(set(CLASS_LABELS) - set(np.unique(target).tolist()))
    if missing:
        raise TrainingInputError(f"Training sample for {experiment.name} lacks classes {missing}. Increase the training rows.")
    pipeline = build_pipeline(experiment, features, options.seed)
    started = time.perf_counter()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        pipeline.fit(frame[features], target)
    details = {
        "train_rows": len(frame),
        "fit_seconds": round(time.perf_counter() - started, 1),
        "converged": not any(issubclass(item.category, ConvergenceWarning) for item in caught),
    }
    return pipeline, details, frame[features].head(RELOAD_CHECK_ROWS)


def select_model(comparison: list) -> str:
    eligible = [row for row in comparison if row["eligible"]]
    if not eligible:
        raise TrainingInputError("No eligible model was trained. Include at least one non-baseline model.")
    best = max(eligible, key=lambda row: (row["macro_f1"], row["balanced_accuracy"]))
    return best["model"]


def contract_checks(data, contract, experiments: list) -> list:
    observed = data.split_counts()
    mismatched = [split for split in SPLIT_NAMES if observed[split] != contract.split_counts[split]]
    leaked = {}
    for experiment in experiments:
        found = forbidden_in(contract.feature_sets[experiment.feature_set], not experiment.eligible)
        if found:
            leaked[experiment.name] = found
    checks = [
        check("split_counts_match_milestone_5", not mismatched, mismatched or "all splits match"),
        check("feature_sets_free_of_leakage", not leaked, leaked or "none"),
    ]
    failed = [item for item in checks if item["status"] == "fail"]
    if failed:
        details = "; ".join(f"{item['check']}: {item['observed']}" for item in failed)
        raise TrainingInputError(f"Input checks failed. {details}")
    return checks


def run_training(options: TrainingOptions) -> dict:
    started = time.perf_counter()
    require_file(options.parquet_path, "Run python -m us_accidents.cli clean first.")
    contract = load_contract(options.contract_directory)
    experiments = chosen_experiments(options.model_names)
    options.model_directory.mkdir(parents=True, exist_ok=True)
    data = AccidentData(options.parquet_path, contract, options.memory_limit_gib)
    try:
        checks = contract_checks(data, contract, experiments)
        comparison, group_rows, class_rows, matrix_rows = [], [], [], []

        def record(name: str, split: str, evaluation) -> None:
            groups, classes, matrices = metric_rows(name, split, evaluation)
            group_rows.extend(groups)
            class_rows.extend(classes)
            matrix_rows.extend(matrices)

        reload_failures = []
        for experiment in experiments:
            features = contract.feature_sets[experiment.feature_set]
            log(f"fitting {experiment.name}")
            pipeline, details, probe = fit_experiment(data, experiment, features, options)
            model_path = options.model_directory / f"{experiment.name}.joblib"
            joblib.dump(pipeline, model_path, compress=3)
            if not np.array_equal(joblib.load(model_path).predict(probe), pipeline.predict(probe)):
                reload_failures.append(experiment.name)
            log(f"scoring {experiment.name} on validation")
            chunks = data.chunks("validation", features, options.evaluation_rows, options.chunk_rows, options.seed)
            evaluation = evaluate(pipeline, features, chunks)
            record(experiment.name, "validation", evaluation)
            scores = summary_scores(evaluation.matrices[OVERALL_GROUP])
            comparison.append(
                {
                    "model": experiment.name,
                    "family": experiment.family,
                    "feature_set": experiment.feature_set,
                    "class_weight": experiment.class_weight or "none",
                    "eligible": experiment.eligible,
                    **details,
                    **scores,
                    "predict_seconds": round(evaluation.predict_seconds, 1),
                    "model_size_mb": round(model_path.stat().st_size / 1_048_576, 2),
                }
            )
            log(
                f"{experiment.name}: macro F1 {scores['macro_f1']:.4f}, "
                f"balanced accuracy {scores['balanced_accuracy']:.4f}, fit {details['fit_seconds']}s"
            )
            del pipeline
            gc.collect()

        selected = select_model(comparison)
        by_name = {experiment.name: experiment for experiment in experiments}
        for name in (BASELINE_NAME, selected):
            features = contract.feature_sets[by_name[name].feature_set]
            pipeline = joblib.load(options.model_directory / f"{name}.joblib")
            log(f"scoring {name} on test")
            chunks = data.chunks("test", features, options.evaluation_rows, options.chunk_rows, options.seed)
            record(name, "test", evaluate(pipeline, features, chunks))
    finally:
        data.close()

    scores = {row["model"]: row["macro_f1"] for row in comparison}
    unconverged = [row["model"] for row in comparison if not row["converged"]]
    checks += [
        check("saved_models_reload_identically", not reload_failures, reload_failures or "all models"),
        check("selected_model_beats_baseline", scores[selected] > scores[BASELINE_NAME],
              f"{scores[selected]:.4f} vs {scores[BASELINE_NAME]:.4f}", "warn"),
        check("all_models_converged", not unconverged, unconverged or "all models", "warn"),
    ]
    totals = {
        split: next(
            row["records"] for row in group_rows
            if row["model"] == selected and row["split"] == split and row["group"] == OVERALL_GROUP
        )
        for split in ("validation", "test")
    }
    run = {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": options.mode,
        "selected_model": selected,
        "selection_rule": SELECTION_RULE,
        "features": contract.feature_sets[by_name[selected].feature_set],
        "class_labels": list(CLASS_LABELS),
        "validation_rows": totals["validation"],
        "test_rows": totals["test"],
        "seed": options.seed,
        "python_version": platform.python_version(),
        "scikit_learn_version": sklearn.__version__,
        "elapsed_seconds": round(time.perf_counter() - started, 1),
        "status_counts": {status: sum(item["status"] == status for item in checks) for status in ("pass", "warn", "fail")},
    }
    (options.model_directory / "selected_model.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    written = write_reports(
        options.report_directory,
        run,
        {
            "comparison": comparison,
            "group_metrics": group_rows,
            "class_metrics": class_rows,
            "confusion_matrices": matrix_rows,
            "validation_checks": checks,
        },
    )
    return {"run": run, "comparison": comparison, "checks": checks, "files": written}
