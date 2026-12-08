import numpy as np
from sklearn.metrics import confusion_matrix

from us_accidents.training.contract import CLASS_LABELS


def count_matrix(actual, predicted) -> np.ndarray:
    return confusion_matrix(actual, predicted, labels=list(CLASS_LABELS))


def safe_ratio(numerator: float, denominator: float):
    return None if denominator == 0 else float(numerator / denominator)


def class_scores(matrix: np.ndarray) -> list:
    rows = []
    for index, label in enumerate(CLASS_LABELS):
        correct = matrix[index, index]
        support = matrix[index, :].sum()
        predicted = matrix[:, index].sum()
        precision = safe_ratio(correct, predicted)
        recall = safe_ratio(correct, support)
        f1 = None if support == 0 else float(2 * correct / (support + predicted))
        rows.append(
            {
                "severity": label,
                "support": int(support),
                "predicted": int(predicted),
                "precision": precision,
                "recall": recall,
                "f1": f1,
            }
        )
    return rows


def summary_scores(matrix: np.ndarray) -> dict:
    present = [row for row in class_scores(matrix) if row["support"] > 0]
    total = int(matrix.sum())
    if total == 0:
        return {
            "records": 0,
            "classes_present": "",
            "macro_f1": None,
            "weighted_f1": None,
            "balanced_accuracy": None,
            "accuracy": None,
        }
    return {
        "records": total,
        "classes_present": " ".join(str(row["severity"]) for row in present),
        "macro_f1": float(np.mean([row["f1"] for row in present])),
        "weighted_f1": float(sum(row["f1"] * row["support"] for row in present) / total),
        "balanced_accuracy": float(np.mean([row["recall"] for row in present])),
        "accuracy": float(np.trace(matrix) / total),
    }
