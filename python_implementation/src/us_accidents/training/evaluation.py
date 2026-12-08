import time
from dataclasses import dataclass, field

import numpy as np

from us_accidents.training.contract import CLASS_LABELS
from us_accidents.training.metrics import count_matrix

OVERALL_GROUP = "all"
DEDUPLICATED_GROUP = "without_same_event"


def empty_matrix() -> np.ndarray:
    return np.zeros((len(CLASS_LABELS), len(CLASS_LABELS)), dtype="int64")


@dataclass
class Evaluation:
    matrices: dict = field(default_factory=dict)
    predict_seconds: float = 0.0

    def add(self, group: str, actual, predicted) -> None:
        if len(actual) == 0:
            return
        current = self.matrices.get(group, empty_matrix())
        self.matrices[group] = current + count_matrix(actual, predicted)


def evaluate(pipeline, features: list, chunks) -> Evaluation:
    result = Evaluation()
    for frame in chunks:
        started = time.perf_counter()
        predicted = pipeline.predict(frame[features])
        result.predict_seconds += time.perf_counter() - started
        actual = frame["Severity"].to_numpy()
        result.add(OVERALL_GROUP, actual, predicted)
        unflagged = ~frame["Flag_Same_Event_Other_ID"].fillna(False).to_numpy(dtype=bool)
        result.add(DEDUPLICATED_GROUP, actual[unflagged], predicted[unflagged])
        sources = frame["Source"].astype("object").fillna("Missing").to_numpy()
        for source in np.unique(sources):
            selected = sources == source
            result.add(str(source), actual[selected], predicted[selected])
    return result
