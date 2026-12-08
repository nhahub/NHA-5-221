import argparse
import time

from us_accidents.ml import dataset, progress, settings
from us_accidents.ml.association import source_proxy_screen
from us_accidents.ml.coverage import build_coverage_tables
from us_accidents.ml.report import relative_text, write_reports
from us_accidents.ml.validation import count_statuses, run_checks


def parse_arguments(arguments=None):
    parser = argparse.ArgumentParser(prog="python -m us_accidents.ml", description="Build the leakage-safe ML dataset with a chronological split and coverage reports")
    parser.add_argument("--project-root", default=None)
    parser.add_argument("--input", default=None)
    parser.add_argument("--train-end", default=settings.DEFAULT_TRAIN_END)
    parser.add_argument("--validation-end", default=settings.DEFAULT_VALIDATION_END)
    parser.add_argument("--memory-limit-gib", type=float, default=None)
    parser.add_argument("--threads", type=int, default=None)
    parser.add_argument("--skip-screen", action="store_true")
    return parser.parse_args(arguments)


def main(arguments=None):
    args = parse_arguments(arguments)
    started = time.perf_counter()
    try:
        train_end, validation_end = dataset.validate_cutoffs(args.train_end, args.validation_end)
        paths = settings.resolve_paths(args.project_root, args.input)
        memory_limit = settings.read_memory_limit_gib(args.memory_limit_gib)
    except ValueError as error:
        progress.error(str(error))
        return 2
    if not paths.input_parquet.is_file():
        progress.error(settings.missing_input_message(paths.input_parquet))
        return 2

    progress.log(f"building ML dataset from {relative_text(paths.input_parquet, paths.root)}")
    connection = dataset.connect(memory_limit, args.threads, paths.temp_directory)
    input_columns = dataset.read_input_columns(connection, paths.input_parquet)
    missing_columns = dataset.find_missing_required_columns(input_columns)
    if missing_columns:
        progress.error("Input Parquet lacks required columns: " + ", ".join(missing_columns))
        return 2
    uncataloged_columns = dataset.find_uncataloged_columns(input_columns)

    progress.run_step(
        "dataset written",
        lambda: dataset.build_ml_dataset(connection, paths.input_parquet, paths.dataset_parquet, train_end, validation_end),
    )
    dataset.register_dataset_view(connection, paths.dataset_parquet)
    dataset_columns = dataset.read_input_columns(connection, paths.dataset_parquet)
    records = connection.execute("SELECT count(*) FROM ml").fetchone()[0]
    progress.log(f"rows: {records}, columns: {len(dataset_columns)}")

    tables = build_coverage_tables(connection, (train_end, validation_end), progress.run_step)
    screen = None
    if not args.skip_screen:
        screen = progress.run_step("source and year proxy screen", lambda: source_proxy_screen(connection))
    checks = run_checks(connection, paths.input_parquet, dataset_columns, tables, train_end, validation_end, uncataloged_columns)
    status_counts = count_statuses(checks)
    context = {
        "input": relative_text(paths.input_parquet, paths.root),
        "dataset": relative_text(paths.dataset_parquet, paths.root),
        "records": records,
        "train_end": train_end,
        "validation_end": validation_end,
        "uncataloged_columns": uncataloged_columns,
        "elapsed_seconds": round(time.perf_counter() - started, 1),
    }
    files_written = write_reports(paths.report_directory, context, tables, checks, status_counts, screen)
    progress.log(f"findings by status: {status_counts}")
    for check in checks:
        if check["status"] in ("warn", "fail"):
            progress.log(f"{check['status'].upper()}  {check['check']}: {check['observed']}")
    progress.log(f"dataset: {relative_text(paths.dataset_parquet, paths.root)}")
    progress.log(f"report: {relative_text(paths.report_directory / 'ml_dataset_report.md', paths.root)}")
    progress.log(f"files written: {files_written}")
    connection.close()
    return 1 if status_counts["fail"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
