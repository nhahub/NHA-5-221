import numpy as np
import pandas as pd

from us_accidents.evaluation.analysis import log_loss_value
from us_accidents.evaluation.predictions import class_probabilities
from us_accidents.training.contract import CLASS_LABELS
from us_accidents.training.metrics import count_matrix, summary_scores

JOINT_GROUPS = {
    "hour_of_day": ("Hour_Sin", "Hour_Cos", "Time_Of_Day"),
    "day_of_week": ("DayOfWeek_Sin", "DayOfWeek_Cos", "IsWeekend"),
    "month_of_year": ("Month_Sin", "Month_Cos"),
    "position": ("Start_Lat", "Start_Lng", "State", "Timezone", "State_County", "State_City"),
    "lighting": ("Sunrise_Sunset", "Civil_Twilight"),
}


def feature_groups(features: list) -> dict:
    groups = {}
    grouped = set()
    for name, members in JOINT_GROUPS.items():
        present = [member for member in members if member in features]
        if present:
            groups[name] = present
            grouped.update(present)
    for feature in features:
        if feature not in grouped:
            groups[feature] = [feature]
    return groups


def scores_for(pipeline, frame: pd.DataFrame, actual: np.ndarray) -> tuple:
    probabilities = class_probabilities(pipeline, frame)
    predicted = np.asarray(CLASS_LABELS)[probabilities.argmax(axis=1)]
    macro = summary_scores(count_matrix(actual, predicted))["macro_f1"]
    return macro, log_loss_value(actual, probabilities.astype("float64"))


def permutation_table(pipeline, sample: pd.DataFrame, features: list, split: str, repeats: int, seed: int) -> pd.DataFrame:
    actual = sample["Severity"].to_numpy(dtype="int64")
    baseline_frame = sample[features].reset_index(drop=True)
    baseline_f1, baseline_loss = scores_for(pipeline, baseline_frame, actual)
    generator = np.random.default_rng(seed)
    rows = []
    for name, members in feature_groups(features).items():
        drops, increases = [], []
        for _ in range(repeats):
            order = generator.permutation(len(baseline_frame))
            shuffled = baseline_frame.copy()
            for member in members:
                shuffled[member] = baseline_frame[member].iloc[order].reset_index(drop=True)
            macro, loss = scores_for(pipeline, shuffled, actual)
            drops.append(baseline_f1 - macro)
            increases.append(loss - baseline_loss)
        rows.append(
            {
                "split": split,
                "feature_group": name,
                "features": " ".join(members),
                "sample_rows": len(baseline_frame),
                "log_loss_increase": float(np.mean(increases)),
                "log_loss_increase_std": float(np.std(increases)),
                "macro_f1_drop": float(np.mean(drops)),
                "macro_f1_drop_std": float(np.std(drops)),
            }
        )
    return pd.DataFrame(rows).sort_values("log_loss_increase", ascending=False)
