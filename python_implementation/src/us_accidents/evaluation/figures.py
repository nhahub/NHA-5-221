from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from us_accidents.training.contract import CLASS_LABELS
from us_accidents.training.metrics import count_matrix

COLORS = ("#0072B2", "#009E73", "#E69F00", "#D55E00")
MARKERS = ("o", "s", "^", "D")
TOP_FEATURE_GROUPS = 15


def save(figure, path: Path) -> Path:
    figure.tight_layout()
    figure.savefig(path, dpi=140)
    plt.close(figure)
    return path


def confusion_figure(scored, split: str, path: Path) -> Path:
    group = scored[scored["split"] == split]
    matrix = count_matrix(group["actual"], group["predicted"])
    totals = matrix.sum(axis=1, keepdims=True)
    shares = np.divide(matrix, totals, out=np.zeros(matrix.shape), where=totals > 0)
    figure, axis = plt.subplots(figsize=(6.4, 5.4))
    image = axis.imshow(shares, cmap="Blues", vmin=0, vmax=1)
    for row in range(len(CLASS_LABELS)):
        for column in range(len(CLASS_LABELS)):
            color = "white" if shares[row, column] > 0.5 else "black"
            text = f"{shares[row, column]:.1%}\n{matrix[row, column]:,}"
            axis.text(column, row, text, ha="center", va="center", color=color, fontsize=8)
    axis.set_xticks(range(len(CLASS_LABELS)), CLASS_LABELS)
    axis.set_yticks(range(len(CLASS_LABELS)), CLASS_LABELS)
    axis.set_xlabel("Predicted severity")
    axis.set_ylabel("Recorded severity")
    axis.set_title(f"Confusion matrix, {split} (row shares and counts)")
    figure.colorbar(image, ax=axis)
    return save(figure, path)


def quarterly_figure(table, value: str, label: str, title: str, path: Path) -> Path:
    quarters = sorted(table["quarter"].astype(str).unique())
    figure, axes = plt.subplots(2, 2, figsize=(10, 6.4), sharex=True)
    for axis, severity, color in zip(axes.flat, CLASS_LABELS, COLORS):
        part = table[table["severity"] == severity].set_index("quarter").reindex(quarters)
        columns = value.split(",")
        for column, style in zip(columns, ("-", "--")):
            axis.plot(quarters, part[column].astype(float), style, marker="o", color=color, label=column.replace("_", " "))
        axis.set_title(f"Severity {severity}")
        axis.set_ylim(0, 1 if len(columns) == 1 else None)
        axis.set_ylabel(label)
        axis.tick_params(axis="x", rotation=45)
        if len(columns) > 1:
            axis.legend(fontsize=8)
    figure.suptitle(title)
    return save(figure, path)


def calibration_figure(table, split: str, path: Path) -> Path:
    figure, axis = plt.subplots(figsize=(6.4, 5.4))
    axis.plot([0, 1], [0, 1], ":", color="grey", label="perfect calibration")
    for severity, color, marker in zip(CLASS_LABELS, COLORS, MARKERS):
        part = table[(table["split"] == split) & (table["severity"] == severity)]
        axis.plot(part["mean_probability"], part["observed_share"], marker=marker, color=color, label=f"severity {severity}")
    axis.set_xlabel("Mean predicted probability")
    axis.set_ylabel("Observed share")
    axis.set_title(f"Probability calibration, {split}")
    axis.legend(fontsize=8)
    return save(figure, path)


def importance_figure(table, split: str, path: Path) -> Path:
    part = table[table["split"] == split].nlargest(TOP_FEATURE_GROUPS, "log_loss_increase").iloc[::-1]
    figure, axis = plt.subplots(figsize=(8, 5.4))
    axis.barh(part["feature_group"], part["log_loss_increase"], xerr=part["log_loss_increase_std"], color=COLORS[0])
    axis.set_xlabel("Increase in log loss when shuffled")
    axis.set_title(f"Permutation importance, {split} sample")
    return save(figure, path)


def build_figures(directory: Path, scored, tables: dict) -> list:
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for split in ("validation", "test"):
        paths.append(confusion_figure(scored, split, directory / f"confusion_{split}.png"))
        paths.append(calibration_figure(tables["calibration"], split, directory / f"calibration_{split}.png"))
        paths.append(importance_figure(tables["permutation_importance"], split, directory / f"importance_{split}.png"))
    paths.append(
        quarterly_figure(tables["quarter_class_metrics"], "recall", "Recall", "Recall by quarter", directory / "recall_by_quarter.png")
    )
    paths.append(
        quarterly_figure(
            tables["quarter_shares"], "actual_share,predicted_share", "Share of records",
            "Recorded and predicted class shares by quarter", directory / "shares_by_quarter.png",
        )
    )
    return paths
