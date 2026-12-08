import argparse
import json
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from us_accidents.api.app import create_app
from us_accidents.api.errors import ApiError
from us_accidents.api.parity import parity_check
from us_accidents.api.profile import build_profile
from us_accidents.api.settings import ApiSettings, environment_settings
from us_accidents.training.contract import TrainingInputError
from us_accidents.training.runner import log

SMOKE_PATHS = (
    "/health",
    "/model/info",
    "/predict/options",
    "/analytics/overview",
    "/analytics/counts?group_by=year",
    "/analytics/counts?group_by=state&limit=5",
    "/analytics/counts?group_by=hour&year=2022&state=CA",
    "/analytics/geography?year=2022",
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m us_accidents.api")
    parser.add_argument("action", choices=["prepare", "check", "serve"])
    parser.add_argument("--input", type=Path, default=ApiSettings.parquet_path)
    parser.add_argument("--contract-dir", type=Path, default=ApiSettings.contract_directory)
    parser.add_argument("--model-dir", type=Path, default=ApiSettings.model_directory)
    parser.add_argument("--evaluation-dir", type=Path, default=ApiSettings.evaluation_directory)
    parser.add_argument("--report-dir", type=Path, default=ApiSettings.report_directory)
    parser.add_argument("--memory-limit-gib", type=float, default=ApiSettings.memory_limit_gib)
    parser.add_argument("--parity-rows", type=int, default=200)
    return parser


def build_settings(arguments: argparse.Namespace) -> ApiSettings:
    return ApiSettings(
        parquet_path=arguments.input,
        contract_directory=arguments.contract_dir,
        model_directory=arguments.model_dir,
        evaluation_directory=arguments.evaluation_dir,
        report_directory=arguments.report_dir,
        memory_limit_gib=arguments.memory_limit_gib,
        **environment_settings(),
    )


def smoke_check(settings: ApiSettings, example: dict | None) -> list:
    client = TestClient(create_app(settings))
    results = []
    for path in SMOKE_PATHS:
        response = client.get(path)
        results.append({"request": f"GET {path}", "status_code": response.status_code, "passed": response.status_code == 200})
        if path == "/health":
            results[-1]["passed"] = response.json()["status"] == "ok"
    if example:
        response = client.post("/predict", json=example["request"])
        results.append({"request": "POST /predict", "status_code": response.status_code, "passed": response.status_code == 200})
        response = client.post("/predict", json={**example["request"], "unexpected": 1})
        results.append({"request": "POST /predict with unknown field", "status_code": response.status_code, "passed": response.status_code == 422})
    return results


def run_check(settings: ApiSettings, parity_rows: int) -> int:
    build_profile(settings)
    log(f"inference profile: {settings.profile_path.as_posix()}")
    parity = parity_check(settings, parity_rows)
    log(
        f"{parity['status'].upper()}  prediction parity: {parity['rows_compared']} rows compared, "
        f"{parity['rows_rejected']} rejected, largest difference {parity['largest_probability_difference']:.2e}"
    )
    results = smoke_check(settings, parity["example"])
    for item in results:
        log(f"{'PASS' if item['passed'] else 'FAIL'}  {item['request']}: {item['status_code']}")
    path = settings.report_directory / "smoke_check.json"
    path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    failed = parity["status"] != "pass" or not all(item["passed"] for item in results)
    log(f"reports: {settings.report_directory.as_posix()}")
    return 1 if failed else 0


def main(argument_list: list | None = None) -> int:
    load_dotenv(".env")
    arguments = build_parser().parse_args(argument_list)
    settings = build_settings(arguments)
    try:
        if arguments.action == "prepare":
            build_profile(settings)
            log(f"inference profile: {settings.profile_path.as_posix()}")
            return 0
        if arguments.action == "check":
            return run_check(settings, arguments.parity_rows)
    except (TrainingInputError, ApiError) as error:
        log(f"ERROR {error}")
        return 2
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port)
    return 0
