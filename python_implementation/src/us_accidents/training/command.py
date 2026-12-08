import argparse
from pathlib import Path

from us_accidents.training.contract import TrainingInputError
from us_accidents.training.runner import TrainingOptions, log, run_training

QUICK_LIMITS = {"train_rows": 60000, "linear_rows": 40000, "forest_rows": 40000, "evaluation_rows": 100000}
FULL_LIMITS = {"train_rows": 800000, "linear_rows": 300000, "forest_rows": 400000, "evaluation_rows": 0}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m us_accidents.training")
    parser.add_argument("--input", type=Path, default=Path("data/processed/us_accidents_clean.parquet"))
    parser.add_argument("--contract-dir", type=Path, default=Path("reports/ml_dataset"))
    parser.add_argument("--report-dir", type=Path, default=Path("reports/model_comparison"))
    parser.add_argument("--model-dir", type=Path, default=Path("artifacts/models"))
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--train-rows", type=int)
    parser.add_argument("--linear-rows", type=int)
    parser.add_argument("--forest-rows", type=int)
    parser.add_argument("--evaluation-rows", type=int)
    parser.add_argument("--chunk-rows", type=int, default=200000)
    parser.add_argument("--memory-limit-gib", type=float, default=3.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--models", nargs="*", default=[])
    return parser


def build_options(arguments: argparse.Namespace) -> TrainingOptions:
    limits = dict(QUICK_LIMITS if arguments.quick else FULL_LIMITS)
    for name in limits:
        value = getattr(arguments, name)
        if value is not None:
            limits[name] = value
    subfolder = "quick" if arguments.quick else ""
    return TrainingOptions(
        parquet_path=arguments.input,
        contract_directory=arguments.contract_dir,
        report_directory=arguments.report_dir / subfolder,
        model_directory=arguments.model_dir / subfolder,
        mode="quick" if arguments.quick else "full",
        chunk_rows=arguments.chunk_rows,
        memory_limit_gib=arguments.memory_limit_gib,
        seed=arguments.seed,
        model_names=tuple(arguments.models),
        **limits,
    )


def main(argument_list: list | None = None) -> int:
    options = build_options(build_parser().parse_args(argument_list))
    try:
        result = run_training(options)
    except TrainingInputError as error:
        log(f"ERROR {error}")
        return 2
    log(f"findings by status: {result['run']['status_counts']}")
    for item in result["checks"]:
        if item["status"] != "pass":
            log(f"{item['status'].upper()}  {item['check']}: {item['observed']}")
    log(f"selected model: {result['run']['selected_model']}")
    log(f"report: {(options.report_directory / 'model_comparison_report.md').as_posix()}")
    log(f"models: {options.model_directory.as_posix()}")
    log(f"files written: {len(result['files'])}")
    return 1 if result["run"]["status_counts"]["fail"] else 0
