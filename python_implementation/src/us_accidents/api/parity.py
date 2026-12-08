import json

import numpy as np

from us_accidents.api.errors import ApiError
from us_accidents.api.features import CATEGORY_INPUTS, NUMERIC_INPUTS, ROAD_FEATURES
from us_accidents.api.prediction import PredictionService
from us_accidents.api.schemas import PredictionRequest
from us_accidents.api.settings import ApiSettings
from us_accidents.evaluation.predictions import class_probabilities
from us_accidents.training.contract import load_contract
from us_accidents.training.data import AccidentData

PARITY_TOLERANCE = 1e-6


def optional(value):
    if value is None or value != value:
        return None
    return value.item() if isinstance(value, np.generic) else value


def request_from_row(row: dict) -> dict:
    payload = {"start_time": row["Start_Time"].isoformat()}
    for field, column in {**NUMERIC_INPUTS, **CATEGORY_INPUTS}.items():
        payload[field] = optional(row[column])
    payload["road_features"] = [name for name in ROAD_FEATURES if bool(row[name])]
    return payload


def parity_check(settings: ApiSettings, row_count: int) -> dict:
    service = PredictionService(settings)
    contract = load_contract(settings.contract_directory)
    wanted = [*NUMERIC_INPUTS.values(), *CATEGORY_INPUTS.values(), *ROAD_FEATURES]
    wanted += [name for name in service.run["features"] if name not in wanted]
    data = AccidentData(settings.parquet_path, contract, settings.memory_limit_gib)
    try:
        frame = data.sample("validation", wanted, row_count * 2, 7).head(row_count).reset_index(drop=True)
    finally:
        data.close()
    expected = class_probabilities(service.pipeline, frame[service.run["features"]])
    compared, rejected, largest, example = 0, 0, 0.0, None
    for position, row in enumerate(frame.to_dict(orient="records")):
        try:
            payload = request_from_row(row)
            response = service.predict(PredictionRequest.model_validate(payload))
        except (ApiError, ValueError):
            rejected += 1
            continue
        served = np.array([item["probability"] for item in response["probabilities"]])
        largest = max(largest, float(np.abs(served - expected[position]).max()))
        compared += 1
        if example is None:
            example = {"request": payload, "response": response}
    passed = compared > 0 and largest <= PARITY_TOLERANCE and rejected <= len(frame) * 0.05
    result = {
        "status": "pass" if passed else "fail",
        "rows_compared": compared,
        "rows_rejected": rejected,
        "largest_probability_difference": largest,
        "model_version": service.version,
        "example": example,
    }
    settings.report_directory.mkdir(parents=True, exist_ok=True)
    (settings.report_directory / "parity_check.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
