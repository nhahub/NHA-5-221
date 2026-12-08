import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from test_model_training import write_project

from us_accidents.api.app import create_app
from us_accidents.api.command import main as api_main
from us_accidents.api.features import ROAD_FEATURES, supported_features
from us_accidents.api.settings import ApiSettings
from us_accidents.training.command import main as train_main

NUMERIC = (
    "Start_Lat", "Start_Lng", "Temperature(F)", "Wind_Chill(F)", "Humidity(%)",
    "Pressure(in)", "Visibility(mi)", "Wind_Speed(mph)", "Precipitation(in)",
)
CATEGORIES = {
    "State": ["CA", "TX"],
    "Timezone": ["US/Pacific", "US/Central"],
    "Wind_Dir_Bucket": ["N", "S", "Unavailable"],
    "Weather_Bucket": ["Clear", "Rain", "Unavailable"],
    "Sunrise_Sunset": ["Day", "Night"],
    "Civil_Twilight": ["Day", "Night"],
}
FEATURES = sorted(supported_features())


def api_frame(rows: int = 3000) -> pd.DataFrame:
    generator = np.random.default_rng(11)
    severity = generator.choice([1, 2, 3, 4], size=rows, p=[0.1, 0.5, 0.25, 0.15])
    year = np.repeat([2019, 2021, 2022], rows // 3)
    minutes = pd.to_timedelta(generator.integers(0, 360 * 24 * 60, size=rows), unit="min")
    start = pd.Series(pd.to_datetime(year.astype(str)) + minutes)
    weekday = start.dt.day_of_week
    columns = {
        "ID": [f"A-{index}" for index in range(rows)],
        "Source": generator.choice(["Source1", "Source2"], size=rows),
        "Severity": severity,
        "Start_Time": start,
        "Flag_Same_Event_Other_ID": generator.random(rows) < 0.05,
        "Year": start.dt.year,
        "Month": start.dt.month,
        "Hour": start.dt.hour,
        "DayOfWeek": weekday,
        "Day_Name": start.dt.day_name(),
        "IsWeekend": weekday >= 5,
        "Time_Of_Day": np.where(start.dt.hour < 12, "Morning", "Later"),
        "Hour_Sin": np.sin(2 * np.pi * start.dt.hour / 24),
        "Hour_Cos": np.cos(2 * np.pi * start.dt.hour / 24),
        "DayOfWeek_Sin": np.sin(2 * np.pi * weekday / 7),
        "DayOfWeek_Cos": np.cos(2 * np.pi * weekday / 7),
        "Month_Sin": np.sin(2 * np.pi * start.dt.month / 12),
        "Month_Cos": np.cos(2 * np.pi * start.dt.month / 12),
        "City": generator.choice(["Alpha", "Beta", None], size=rows),
        "County": generator.choice(["North", "South"], size=rows),
    }
    for name in NUMERIC:
        values = severity * 5 + generator.normal(30, 3, size=rows)
        if name not in ("Start_Lat", "Start_Lng"):
            values[::13] = np.nan
        columns[name] = values
    for name, choices in CATEGORIES.items():
        columns[name] = generator.choice(choices, size=rows)
    for name in ROAD_FEATURES:
        columns[name] = generator.random(rows) < 0.2
    return pd.DataFrame(columns)


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    folder = write_project(tmp_path_factory.mktemp("api"), api_frame())
    summary_path = folder / "ml_dataset" / "ml_dataset_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["feature_sets"]["core"] = FEATURES
    summary_path.write_text(json.dumps(summary), encoding="utf-8")
    status = train_main(
        [
            "--input", str(folder / "clean.parquet"),
            "--contract-dir", str(folder / "ml_dataset"),
            "--report-dir", str(folder / "reports"),
            "--model-dir", str(folder / "models"),
            "--memory-limit-gib", "1",
            "--models", "boosting_unweighted_core",
        ]
    )
    assert status == 0
    assert api_main(["check", *command_arguments(folder)]) == 0
    return folder


def command_arguments(folder) -> list:
    return [
        "--input", str(folder / "clean.parquet"),
        "--contract-dir", str(folder / "ml_dataset"),
        "--model-dir", str(folder / "models"),
        "--evaluation-dir", str(folder / "evaluation"),
        "--report-dir", str(folder / "api"),
        "--memory-limit-gib", "1",
        "--parity-rows", "60",
    ]


def settings_for(folder, **changes) -> ApiSettings:
    values = {
        "parquet_path": folder / "clean.parquet",
        "contract_directory": folder / "ml_dataset",
        "model_directory": folder / "models",
        "evaluation_directory": folder / "evaluation",
        "report_directory": folder / "api",
        "memory_limit_gib": 1.0,
    }
    return ApiSettings(**{**values, **changes})


@pytest.fixture(scope="module")
def client(project):
    return TestClient(create_app(settings_for(project)))


@pytest.fixture(scope="module")
def payload(project):
    parity = json.loads((project / "api" / "parity_check.json").read_text(encoding="utf-8"))
    return parity["example"]["request"]


def test_served_predictions_match_the_pipeline(project):
    parity = json.loads((project / "api" / "parity_check.json").read_text(encoding="utf-8"))
    assert parity["status"] == "pass"
    assert parity["rows_compared"] == 60
    assert parity["largest_probability_difference"] <= 1e-6


def test_health_reports_ready(client):
    assert client.get("/health").json() == {"status": "ok", "model_loaded": True, "data_available": True}


def test_model_information_lists_features(client):
    body = client.get("/model/info").json()
    assert body["features"] == FEATURES
    assert body["model_version"].startswith("boosting_unweighted_core@")


def test_valid_prediction_shape(client, payload):
    body = client.post("/predict", json=payload).json()
    assert body["predicted_severity"] in {1, 2, 3, 4}
    assert sum(item["probability"] for item in body["probabilities"]) == pytest.approx(1.0, abs=1e-5)
    assert "not injury or fatality" in body["disclaimer"]


def test_unavailable_weather_is_reported_as_imputed(client, payload):
    body = client.post("/predict", json={**payload, "temperature_f": None}).json()
    assert "temperature_f" in body["imputed_fields"]


@pytest.mark.parametrize(
    "change",
    [
        {"state": "ZZ"},
        {"latitude": 500},
        {"latitude": "33"},
        {"weather": "Meteor"},
        {"road_features": ["Junction", "Junction"]},
        {"road_features": ["Bridge"]},
        {"start_time": "2022-01-01T10:00:00+02:00"},
        {"End_Time": "2022-01-01T10:00:00"},
    ],
)
def test_invalid_prediction_input_is_rejected(client, payload, change):
    response = client.post("/predict", json={**payload, **change})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_input"


def test_missing_field_is_not_filled_silently(client, payload):
    reduced = {name: value for name, value in payload.items() if name != "road_features"}
    assert client.post("/predict", json=reduced).status_code == 422


def test_counts_match_the_data(client, project):
    frame = pd.read_parquet(project / "clean.parquet")
    body = client.get("/analytics/counts", params={"group_by": "state", "year": 2021}).json()
    expected = frame[frame.Year == 2021].State.value_counts().to_dict()
    assert {row["key"]: row["records"] for row in body["rows"]} == expected
    assert body["denominator"] == sum(expected.values())


def test_overview_and_geography_totals_agree(client):
    overview = client.get("/analytics/overview", params={"severity": 4}).json()
    cells = client.get("/analytics/geography", params={"severity": 4}).json()["cells"]
    assert sum(cell["records"] for cell in cells) == overview["records"]


def test_empty_selection_is_handled(client):
    body = client.get("/analytics/counts", params={"group_by": "hour", "state": "ZZ"}).json()
    assert body["denominator"] == 0
    assert body["rows"] == []


@pytest.mark.parametrize(
    "query",
    ["group_by=Description", "group_by=year&state=CA';DROP", "group_by=year&year=1990", "group_by=year&limit=9999"],
)
def test_analytics_parameters_are_allowlisted(client, query):
    assert client.get(f"/analytics/counts?{query}").status_code == 422


def test_missing_model_returns_service_unavailable(project, tmp_path, payload):
    client = TestClient(create_app(settings_for(project, model_directory=tmp_path)))
    assert client.post("/predict", json=payload).status_code == 503
    assert client.get("/health").json()["status"] == "degraded"
    assert client.get("/analytics/overview").status_code == 200


def test_cors_allows_only_configured_origins(client):
    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    blocked = client.get("/health", headers={"Origin": "http://example.com"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in blocked.headers


def test_malformed_json_is_reported_on_the_body(client):
    response = client.post("/predict", content="{bad", headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "body"
