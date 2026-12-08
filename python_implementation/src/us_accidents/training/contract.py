import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

CLASS_LABELS = (1, 2, 3, 4)
SPLIT_NAMES = ("train", "validation", "test")
METADATA_COLUMNS = ("ID", "Source", "Severity", "Start_Time", "Flag_Same_Event_Other_ID")
SOURCE_FEATURE = "meta_Source"
GEO_KEYS = {"State_County": ("State", "County"), "State_City": ("State", "City")}
CATEGORICAL_FEATURES = (
    "Time_Of_Day",
    "State",
    "Timezone",
    "Wind_Dir_Bucket",
    "Weather_Bucket",
    "Sunrise_Sunset",
    "Civil_Twilight",
    SOURCE_FEATURE,
)
FORBIDDEN_FEATURES = frozenset(
    {
        "ID",
        "Source",
        "Severity",
        "Severity_Label",
        "Start_Time",
        "Year",
        "End_Time",
        "Duration_min",
        "Distance(mi)",
        "End_Lat",
        "End_Lng",
        "End_Coordinates_Missing",
        "Flag_End_Before_Start",
        "Flag_Same_Event_Other_ID",
        "Flag_Duplicate_ID_Conflict",
    }
)


class TrainingInputError(Exception):
    pass


@dataclass(frozen=True)
class DatasetContract:
    train_end: str
    validation_end: str
    feature_sets: dict
    split_counts: dict


def require_file(path: Path, remedy: str) -> Path:
    if not path.is_file():
        raise TrainingInputError(f"Missing file: {path.as_posix()}. {remedy}")
    return path


def load_contract(report_directory: Path) -> DatasetContract:
    remedy = "Run python -m us_accidents.ml first."
    summary_path = require_file(report_directory / "ml_dataset_summary.json", remedy)
    counts_path = require_file(report_directory / "tables" / "split_summary.csv", remedy)
    summary = json.loads(summary_path.read_text(encoding="utf-8-sig"))
    counts = pd.read_csv(counts_path)
    split_counts = {
        row.split: {
            "records": int(row.records),
            **{label: int(getattr(row, f"severity_{label}")) for label in CLASS_LABELS},
        }
        for row in counts.itertuples(index=False)
    }
    return DatasetContract(
        train_end=summary["train_end"],
        validation_end=summary["validation_end"],
        feature_sets=summary["feature_sets"],
        split_counts=split_counts,
    )


def forbidden_in(features: list, allow_source: bool) -> list:
    found = sorted(set(features) & FORBIDDEN_FEATURES)
    if SOURCE_FEATURE in features and not allow_source:
        found.append(SOURCE_FEATURE)
    return found
