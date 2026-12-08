import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from us_accidents.evaluation.predictions import PROBABILITY_COLUMNS
from us_accidents.training.contract import CLASS_LABELS
from us_accidents.training.metrics import class_scores, count_matrix, summary_scores

CALIBRATION_BINS = 10
MINIMUM_STATE_RECORDS = 1000
PROBABILITY_FLOOR = 1e-15


def group_tables(scored: pd.DataFrame, keys: list) -> tuple:
    summaries, classes = [], []
    for values, group in scored.groupby(keys, observed=True):
        key = dict(zip(keys, values))
        matrix = count_matrix(group["actual"], group["predicted"])
        summaries.append({**key, **summary_scores(matrix)})
        classes.extend({**key, **row} for row in class_scores(matrix))
    return pd.DataFrame(summaries), pd.DataFrame(classes)


def share_table(scored: pd.DataFrame, keys: list) -> pd.DataFrame:
    rows = []
    for values, group in scored.groupby(keys, observed=True):
        key = dict(zip(keys, values))
        for index, label in enumerate(CLASS_LABELS):
            rows.append(
                {
                    **key,
                    "severity": label,
                    "records": len(group),
                    "actual_share": float((group["actual"] == label).mean()),
                    "predicted_share": float((group["predicted"] == label).mean()),
                    "mean_probability": float(group[PROBABILITY_COLUMNS[index]].mean()),
                }
            )
    return pd.DataFrame(rows)


def error_table(scored: pd.DataFrame) -> pd.DataFrame:
    counts = (
        scored.groupby(["split", "source", "actual", "predicted"], observed=True)
        .size()
        .reset_index(name="records")
    )
    totals = counts.groupby(["split", "source", "actual"], observed=True)["records"].transform("sum")
    counts["share_of_actual"] = counts["records"] / totals
    return counts


def log_loss_value(actual: np.ndarray, probabilities: np.ndarray) -> float:
    chosen = probabilities[np.arange(len(actual)), actual - 1]
    return float(-np.log(np.clip(chosen, PROBABILITY_FLOOR, 1.0)).mean())


def brier_value(actual: np.ndarray, probabilities: np.ndarray) -> float:
    total = 0.0
    for index, label in enumerate(CLASS_LABELS):
        total += float(np.square(probabilities[:, index] - (actual == label)).mean())
    return total


def probability_tables(scored: pd.DataFrame, priors: np.ndarray) -> tuple:
    overall, ranking = [], []
    for split, group in scored.groupby("split", observed=True):
        actual = group["actual"].to_numpy(dtype="int64")
        probabilities = group[PROBABILITY_COLUMNS].to_numpy(dtype="float64")
        constant = np.tile(priors, (len(actual), 1))
        for name, values in (("model", probabilities), ("training_class_shares", constant)):
            overall.append(
                {
                    "split": split,
                    "predictor": name,
                    "log_loss": log_loss_value(actual, values),
                    "brier_score": brier_value(actual, values),
                }
            )
        for index, label in enumerate(CLASS_LABELS):
            positive = actual == label
            precision = float(average_precision_score(positive, probabilities[:, index])) if positive.any() else None
            prevalence = float(positive.mean())
            ranking.append(
                {
                    "split": split,
                    "severity": label,
                    "prevalence": prevalence,
                    "average_precision": precision,
                    "lift_over_prevalence": None if not precision else precision / prevalence,
                }
            )
    return pd.DataFrame(overall), pd.DataFrame(ranking)


def calibration_table(scored: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for split, group in scored.groupby("split", observed=True):
        for index, label in enumerate(CLASS_LABELS):
            probability = group[PROBABILITY_COLUMNS[index]].to_numpy(dtype="float64")
            positive = (group["actual"] == label).to_numpy()
            bins = np.minimum((probability * CALIBRATION_BINS).astype(int), CALIBRATION_BINS - 1)
            for number in np.unique(bins):
                selected = bins == number
                rows.append(
                    {
                        "split": split,
                        "severity": label,
                        "bin_lower": number / CALIBRATION_BINS,
                        "records": int(selected.sum()),
                        "mean_probability": float(probability[selected].mean()),
                        "observed_share": float(positive[selected].mean()),
                    }
                )
    return pd.DataFrame(rows)


def state_table(scored: pd.DataFrame, minimum_records: int) -> pd.DataFrame:
    test = scored[scored["split"] == "test"]
    summaries, _ = group_tables(test, ["state"])
    large = summaries[summaries["records"] >= minimum_records]
    return large.sort_values("records", ascending=False)
