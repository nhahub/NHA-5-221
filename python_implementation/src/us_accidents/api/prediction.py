import json

import joblib
import numpy as np
import pandas as pd

from us_accidents.api.errors import invalid_input, unavailable
from us_accidents.api.features import CATEGORY_INPUTS, NUMERIC_INPUTS, ROAD_FEATURES
from us_accidents.api.profile import load_profile
from us_accidents.api.schemas import PredictionRequest
from us_accidents.api.settings import ApiSettings
from us_accidents.evaluation.predictions import class_probabilities
from us_accidents.training.contract import CLASS_LABELS

DISCLAIMER = (
    "Severity is the dataset's reported traffic-impact category. It is not injury or fatality risk, "
    "not a forecast that an accident will occur, and not safety or emergency advice."
)
INTERPRETATIONS = {
    1: "Category 1 of 4: the lowest reported impact on traffic.",
    2: "Category 2 of 4: a lower-middle reported impact on traffic.",
    3: "Category 3 of 4: an upper-middle reported impact on traffic.",
    4: "Category 4 of 4: the highest reported impact on traffic.",
}


def validate_request(request: PredictionRequest, profile: dict) -> None:
    details = []
    for field in NUMERIC_INPUTS:
        value = getattr(request, field)
        limits = profile["numeric_ranges"][field]
        if value is not None and not limits["minimum"] <= value <= limits["maximum"]:
            details.append({"field": field, "message": f"Must be between {limits['minimum']} and {limits['maximum']}."})
    for field in CATEGORY_INPUTS:
        value = getattr(request, field)
        if value is not None and value not in profile["categories"][field]:
            details.append({"field": field, "message": "Not an accepted value. See /predict/options."})
    if len(set(request.road_features)) != len(request.road_features):
        details.append({"field": "road_features", "message": "Values must not repeat."})
    if details:
        raise invalid_input(details)


def feature_values(request: PredictionRequest, profile: dict) -> dict:
    moment = request.start_time
    values = {}
    for group, key in (("hour", moment.hour), ("weekday", moment.isoweekday()), ("month", moment.month)):
        values.update(profile["time_features"][group][str(key)])
    for field, column in NUMERIC_INPUTS.items():
        value = getattr(request, field)
        values[column] = np.nan if value is None else float(value)
    for field, column in CATEGORY_INPUTS.items():
        values[column] = getattr(request, field)
    for column in ROAD_FEATURES:
        values[column] = column in request.road_features
    return values


class PredictionService:
    def __init__(self, settings: ApiSettings):
        self.settings = settings
        run_path = settings.model_directory / "selected_model.json"
        if not run_path.is_file():
            raise unavailable("No trained model was found. Run python -m us_accidents.training.")
        self.run = json.loads(run_path.read_text(encoding="utf-8"))
        model_path = settings.model_directory / f"{self.run['selected_model']}.joblib"
        if not model_path.is_file():
            raise unavailable("The selected model file was not found. Run python -m us_accidents.training.")
        self.profile = load_profile(settings, self.run)
        self.pipeline = joblib.load(model_path)
        self.class_results = self.read_evaluation("split_class_metrics.csv")

    def read_evaluation(self, name: str) -> list:
        path = self.settings.evaluation_directory / name
        if not path.is_file():
            return []
        table = pd.read_csv(path)
        return json.loads(table.to_json(orient="records"))

    @property
    def version(self) -> str:
        return f"{self.run['selected_model']}@{self.run['generated_utc']}"

    def reliability(self, severity: int) -> str:
        for row in self.class_results:
            if row["split"] == "test" and row["severity"] == severity and row["precision"] is not None:
                return (
                    f"On the 2022-2023 test period, {row['precision']:.1%} of predictions of category {severity} "
                    f"matched the record, and the model found {row['recall']:.1%} of recorded category {severity} cases."
                )
        return "Test reliability figures are unavailable. Run python -m us_accidents.evaluation."

    def predict(self, request: PredictionRequest) -> dict:
        validate_request(request, self.profile)
        values = feature_values(request, self.profile)
        frame = pd.DataFrame([{name: values[name] for name in self.run["features"]}])
        probabilities = class_probabilities(self.pipeline, frame)[0]
        severity = CLASS_LABELS[int(probabilities.argmax())]
        imputed = [field for field, column in NUMERIC_INPUTS.items() if column in frame and getattr(request, field) is None]
        return {
            "predicted_severity": severity,
            "interpretation": INTERPRETATIONS[severity],
            "probabilities": [
                {"severity": label, "probability": float(value)} for label, value in zip(CLASS_LABELS, probabilities)
            ],
            "model_version": self.version,
            "imputed_fields": imputed,
            "reliability": self.reliability(severity),
            "disclaimer": DISCLAIMER,
        }

    def options(self) -> dict:
        return {
            "categories": self.profile["categories"],
            "numeric_ranges": self.profile["numeric_ranges"],
            "road_features": list(ROAD_FEATURES),
            "nullable_fields": [
                "timezone", "temperature_f", "wind_chill_f", "humidity_percent", "pressure_in",
                "visibility_mi", "wind_speed_mph", "precipitation_in", "sunrise_sunset", "civil_twilight",
            ],
        }

    def information(self) -> dict:
        return {
            "model_version": self.version,
            "target": "Severity (1-4), reported traffic impact",
            "features": self.run["features"],
            "selection_rule": self.run["selection_rule"],
            "split_metrics": self.read_evaluation("split_metrics.csv"),
            "class_metrics": self.class_results,
            "limitations": DISCLAIMER,
        }
