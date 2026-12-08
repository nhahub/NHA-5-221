import numpy as np
import pandas as pd

from us_accidents.training.contract import CLASS_LABELS

PROBABILITY_COLUMNS = [f"probability_{label}" for label in CLASS_LABELS]
TEXT_COLUMNS = ("split", "source", "state", "quarter")


def class_probabilities(pipeline, frame: pd.DataFrame) -> np.ndarray:
    raw = pipeline.predict_proba(frame)
    aligned = np.zeros((len(frame), len(CLASS_LABELS)), dtype="float32")
    for position, label in enumerate(pipeline.classes_):
        aligned[:, CLASS_LABELS.index(int(label))] = raw[:, position]
    return aligned


def quarter_labels(start_times: pd.Series) -> np.ndarray:
    return (start_times.dt.year.astype(str) + "-Q" + start_times.dt.quarter.astype(str)).to_numpy()


def score_chunk(pipeline, features: list, split: str, frame: pd.DataFrame) -> pd.DataFrame:
    probabilities = class_probabilities(pipeline, frame[features])
    scored = pd.DataFrame(probabilities, columns=PROBABILITY_COLUMNS)
    scored["actual"] = frame["Severity"].to_numpy(dtype="int8")
    scored["predicted"] = np.asarray(CLASS_LABELS, dtype="int8")[probabilities.argmax(axis=1)]
    scored["same_event"] = frame["Flag_Same_Event_Other_ID"].fillna(False).to_numpy(dtype=bool)
    scored["split"] = split
    scored["source"] = frame["Source"].astype("object").fillna("Missing").to_numpy()
    scored["state"] = frame["state_name"].astype("object").fillna("Missing").to_numpy()
    scored["quarter"] = quarter_labels(frame["Start_Time"])
    return scored.astype({name: "category" for name in TEXT_COLUMNS})


def score_split(data, pipeline, features: list, split: str, row_limit: int, chunk_rows: int, seed: int) -> pd.DataFrame:
    requested = [*features, "state_name"]
    parts = [
        score_chunk(pipeline, features, split, frame)
        for frame in data.chunks(split, requested, row_limit, chunk_rows, seed)
    ]
    combined = pd.concat(parts, ignore_index=True)
    return combined.astype({name: "category" for name in TEXT_COLUMNS})
