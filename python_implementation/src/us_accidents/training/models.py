from dataclasses import dataclass

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from us_accidents.training.preprocessing import build_preprocessor, categorical_mask

BASELINE_NAME = "dummy_majority"


@dataclass(frozen=True)
class Experiment:
    name: str
    family: str
    feature_set: str
    class_weight: str | None
    row_group: str
    eligible: bool


EXPERIMENTS = (
    Experiment(BASELINE_NAME, "dummy", "core", None, "main", False),
    Experiment("logistic_core", "logistic", "core", "balanced", "linear", True),
    Experiment("tree_core", "tree", "core", "balanced", "main", True),
    Experiment("forest_core", "forest", "core", "balanced", "forest", True),
    Experiment("boosting_core", "boosting", "core", "balanced", "main", True),
    Experiment("boosting_unweighted_core", "boosting", "core", None, "main", True),
    Experiment("boosting_missingness", "boosting", "core_plus_missingness", "balanced", "main", True),
    Experiment("boosting_geo_keys", "boosting", "core_plus_geo_keys", "balanced", "main", True),
    Experiment("boosting_full_candidate", "boosting", "full_candidate", "balanced", "main", True),
    Experiment("boosting_source_ablation", "boosting", "ablation_with_source", "balanced", "main", False),
)


def build_estimator(experiment: Experiment, features: list, seed: int):
    if experiment.family == "dummy":
        return DummyClassifier(strategy="most_frequent")
    if experiment.family == "logistic":
        return LogisticRegression(class_weight=experiment.class_weight, max_iter=400, C=1.0)
    if experiment.family == "tree":
        return DecisionTreeClassifier(
            class_weight=experiment.class_weight, max_depth=16, min_samples_leaf=100, random_state=seed
        )
    if experiment.family == "forest":
        return RandomForestClassifier(
            class_weight=experiment.class_weight,
            n_estimators=100,
            max_depth=18,
            min_samples_leaf=50,
            n_jobs=-1,
            random_state=seed,
        )
    return HistGradientBoostingClassifier(
        class_weight=experiment.class_weight,
        categorical_features=categorical_mask(features),
        learning_rate=0.08,
        max_iter=200,
        max_leaf_nodes=63,
        min_samples_leaf=200,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=seed,
    )


def build_pipeline(experiment: Experiment, features: list, seed: int) -> Pipeline:
    style = "linear" if experiment.family == "logistic" else "tree"
    return Pipeline(
        [
            ("preprocess", build_preprocessor(features, style)),
            ("model", build_estimator(experiment, features, seed)),
        ]
    )
