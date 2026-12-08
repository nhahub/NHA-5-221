# Prediction and analytics API

## Commands

| Command | Purpose |
| --- | --- |
| `python -m us_accidents.api prepare` | Builds `artifacts/models/inference_profile.json` from the cleaned data. |
| `python -m us_accidents.api check` | Prepares, compares served predictions with the saved pipeline and calls the endpoints. |
| `python -m us_accidents.api serve` | Starts the service on `127.0.0.1:8000`. |

Run `prepare` or `check` again after every training run. Interactive documentation is at `/docs`.

Optional environment settings: `US_ACCIDENTS_API_HOST`, `US_ACCIDENTS_API_PORT` and `US_ACCIDENTS_CORS_ORIGINS` (comma separated). The service has no authentication and is intended for local use.

## Endpoints

| Method and path | Result |
| --- | --- |
| `GET /health` | Model and data availability. |
| `GET /model/info` | Model version, features, evaluation metrics and limitations. |
| `GET /predict/options` | Accepted categories, numeric ranges, road features and nullable fields. |
| `POST /predict` | Predicted severity, class probabilities, imputed fields, reliability and disclaimer. |
| `GET /analytics/overview` | Record, state and city counts and the severity 3 and 4 share. |
| `GET /analytics/counts` | Counts by `year`, `month`, `weekday`, `hour`, `time_of_day`, `severity`, `state`, `city`, `timezone`, `weather` or `source`. |
| `GET /analytics/geography` | Recorded counts in one degree cells. |

Analytics endpoints accept `year`, `state` and `severity`. `counts` also requires `group_by` and accepts `limit` from 1 to 200. Only these allowlisted operations exist and all values are passed as query parameters.

## Prediction input

`examples/predict_request.json` shows a complete request. Every field is required. Weather measurements, `timezone`, `sunrise_sunset` and `civil_twilight` accept `null` when unavailable; the saved pipeline then applies its training imputation. `road_features` lists the annotations present and may be empty. `start_time` is local time without a UTC offset. Unknown fields are rejected.

Calendar features are derived from lookups taken from the cleaned data, so serving uses the same values as training.

## Errors

Errors have the form `{"error": {"code", "message", "details"}}` with status 422 for invalid input, 503 when the model, profile or data is unavailable and 500 for unexpected failures.
