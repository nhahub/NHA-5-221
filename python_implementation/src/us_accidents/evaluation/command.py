import argparse
from pathlib import Path

from us_accidents.evaluation.analysis import MINIMUM_STATE_RECORDS
from us_accidents.evaluation.runner import EvaluationOptions, run_evaluation
from us_accidents.training.contract import TrainingInputError
from us_accidents.training.runner import log


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m us_accidents.evaluation")
    parser.add_argument("--input", type=Path, default=Path("data/processed/us_accidents_clean.parquet"))
    parser.add_argument("--contract-dir", type=Path, default=Path("reports/ml_dataset"))
    parser.add_argument("--comparison-dir", type=Path, default=Path("reports/model_comparison"))
    parser.add_argument("--model-dir", type=Path, default=Path("artifacts/models"))
    parser.add_argument("--report-dir", type=Path, default=Path("reports/evaluation"))
    parser.add_argument("--figure-dir", type=Path, default=Path("reports/figures/evaluation"))
    parser.add_argument("--card-path", type=Path, default=Path("docs/model_card.md"))
    parser.add_argument("--evaluation-rows", type=int, default=0)
    parser.add_argument("--importance-rows", type=int, default=50000)
    parser.add_argument("--importance-repeats", type=int, default=3)
    parser.add_argument("--minimum-state-records", type=int, default=MINIMUM_STATE_RECORDS)
    parser.add_argument("--chunk-rows", type=int, default=200000)
    parser.add_argument("--memory-limit-gib", type=float, default=3.0)
    parser.add_argument("--seed", type=int, default=42)
    return parser


def build_options(arguments: argparse.Namespace) -> EvaluationOptions:
    return EvaluationOptions(
        parquet_path=arguments.input,
        contract_directory=arguments.contract_dir,
        comparison_directory=arguments.comparison_dir,
        model_directory=arguments.model_dir,
        report_directory=arguments.report_dir,
        figure_directory=arguments.figure_dir,
        card_path=arguments.card_path,
        mode="full" if arguments.evaluation_rows <= 0 else "sample",
        evaluation_rows=arguments.evaluation_rows,
        importance_rows=arguments.importance_rows,
        importance_repeats=arguments.importance_repeats,
        minimum_state_records=arguments.minimum_state_records,
        chunk_rows=arguments.chunk_rows,
        memory_limit_gib=arguments.memory_limit_gib,
        seed=arguments.seed,
    )


def main(argument_list: list | None = None) -> int:
    options = build_options(build_parser().parse_args(argument_list))
    try:
        result = run_evaluation(options)
    except TrainingInputError as error:
        log(f"ERROR {error}")
        return 2
    log(f"findings by status: {result['summary']['status_counts']}")
    for item in result["checks"]:
        if item["status"] in ("warn", "fail"):
            log(f"{item['status'].upper()}  {item['check']}: {item['observed']}")
    log(f"model card: {options.card_path.as_posix()}")
    log(f"reports: {options.report_directory.as_posix()}")
    log(f"figures: {options.figure_directory.as_posix()}")
    log(f"files written: {len(result['files'])}")
    return 1 if result["summary"]["status_counts"]["fail"] else 0
