import argparse
import logging
import platform
import shutil
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import psutil

from us_accidents.audit.report import write_audit_outputs
from us_accidents.audit.runner import run_audit
from us_accidents.cleaning.report import write_cleaning_outputs
from us_accidents.cleaning.rules import OUTPUT_FILE_NAME, SAMPLE_OUTPUT_FILE_NAME
from us_accidents.cleaning.runner import run_cleaning
from us_accidents.cleaning.stages import MissingColumnsError
from us_accidents.config import Settings, load_settings
from us_accidents.data.inventory import describe_file, write_inventory
from us_accidents.data.profile_report import write_profile_outputs
from us_accidents.data.profiling import profile_source
from us_accidents.data.sources import CACHE_FILE_NAME, open_profile_connection, remove_cache_files
from us_accidents.eda.report import write_eda_outputs
from us_accidents.eda.runner import EdaInputError, open_processed_connection, run_eda
from us_accidents.reporting import write_json

REQUIRED_PACKAGES = ["duckdb", "matplotlib", "numpy", "pandas", "psutil", "pyarrow", "python-dotenv"]
MINIMUM_PYTHON = (3, 10)
BYTES_PER_GIB = 1024**3


def package_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def collect_environment_report(settings: Settings) -> dict:
    memory = psutil.virtual_memory()
    disk = shutil.disk_usage(settings.project_root)
    packages = {name: package_version(name) for name in REQUIRED_PACKAGES}
    raw_csv = describe_file(settings.raw_csv_path)
    clean_parquet = describe_file(settings.clean_parquet_path)

    checks = {
        "python_version_supported": sys.version_info[:2] >= MINIMUM_PYTHON,
        "required_packages_installed": all(version is not None for version in packages.values()),
        "raw_csv_configured": raw_csv["configured"],
        "raw_csv_found": raw_csv["exists"],
    }

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "project_root": str(settings.project_root),
        "packages": packages,
        "memory_total_gib": round(memory.total / BYTES_PER_GIB, 2),
        "memory_available_gib": round(memory.available / BYTES_PER_GIB, 2),
        "disk_free_gib": round(disk.free / BYTES_PER_GIB, 2),
        "raw_csv": raw_csv,
        "clean_parquet": clean_parquet,
        "checks": checks,
    }


def run_check(settings: Settings) -> int:
    report = collect_environment_report(settings)
    output_path = write_json(settings.data_quality_dir / "environment_check.json", report)

    print(f"Python: {report['python_version']}")
    print(f"Memory available: {report['memory_available_gib']} GiB of {report['memory_total_gib']} GiB")
    print(f"Disk free: {report['disk_free_gib']} GiB")
    for name, version in report["packages"].items():
        print(f"Package {name}: {version or 'MISSING'}")
    print(f"Raw CSV: {report['raw_csv']}")
    print(f"Clean Parquet: {report['clean_parquet']}")
    for name, passed in report["checks"].items():
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"Report written to: {output_path}")

    return 0 if all(report["checks"].values()) else 1


def select_targets(settings: Settings, dataset: str) -> list[tuple[str, str, Path | None]]:
    candidates = [
        ("csv", "raw_csv", settings.raw_csv_path),
        ("parquet", "clean_parquet", settings.clean_parquet_path),
    ]
    return [candidate for candidate in candidates if dataset in ("all", candidate[0])]


def run_inventory(settings: Settings) -> int:
    written = write_inventory(settings, settings.data_quality_dir)
    for path in written:
        print(f"Written: {path}")
    return 0


def run_profile(settings: Settings, arguments: argparse.Namespace) -> int:
    targets = select_targets(settings, arguments.dataset)
    available = []
    for kind, label, path in targets:
        if path is None:
            if arguments.dataset != "all":
                print(f"FAIL  {label}: path is not configured in .env")
                return 1
            print(f"SKIP  {label}: path is not configured in .env")
            continue
        if not path.is_file():
            print(f"FAIL  {label}: file not found at {path}")
            return 1
        available.append((kind, label, path))
    if not available:
        print("FAIL  no dataset is configured")
        return 1

    output_dir = settings.data_quality_dir
    if arguments.sample_rows is not None:
        output_dir = output_dir / "sample"
    written = write_inventory(settings, output_dir)

    for kind, label, path in available:
        logging.getLogger("us_accidents").info("profiling %s", label)
        with open_profile_connection(
            settings,
            kind,
            path,
            arguments.sample_rows,
            arguments.memory_limit_gib,
            arguments.threads,
            arguments.keep_cache,
        ) as connection:
            profile = profile_source(connection, arguments.batch_size)
        written.extend(write_profile_outputs(profile, label, path, arguments.sample_rows, output_dir))

    for path in written:
        print(f"Written: {path}")
    return 0


def run_audit_command(settings: Settings, arguments: argparse.Namespace) -> int:
    kind, label, path = select_targets(settings, arguments.dataset)[0]
    if path is None:
        print(f"FAIL  {label}: path is not configured in .env")
        return 1
    if not path.is_file():
        print(f"FAIL  {label}: file not found at {path}")
        return 1

    output_dir = settings.data_quality_dir
    if arguments.sample_rows is not None:
        output_dir = output_dir / "sample"
    output_dir = output_dir / "audit"

    logging.getLogger("us_accidents").info("auditing %s", label)
    with open_profile_connection(
        settings,
        kind,
        path,
        arguments.sample_rows,
        arguments.memory_limit_gib,
        arguments.threads,
        arguments.keep_cache,
    ) as connection:
        audit = run_audit(connection, arguments.batch_size)
    written = write_audit_outputs(audit, label, path, arguments.sample_rows, output_dir)

    print(f"Findings by status: {audit['status_counts']}")
    print(f"Report: {output_dir / 'data_quality_audit.md'}")
    print(f"Summary: {output_dir / 'validation_summary.json'}")
    print(f"Files written: {len(written)}")
    return 0


def run_clean_command(settings: Settings, arguments: argparse.Namespace) -> int:
    path = settings.raw_csv_path
    if path is None:
        print("FAIL  raw_csv: path is not configured in .env")
        return 1
    if not path.is_file():
        print(f"FAIL  raw_csv: file not found at {path}")
        return 1

    report_dir = settings.cleaning_dir
    output_path = settings.processed_dir / OUTPUT_FILE_NAME
    if arguments.sample_rows is not None:
        report_dir = report_dir / "sample"
        output_path = settings.processed_dir / "sample" / SAMPLE_OUTPUT_FILE_NAME

    logging.getLogger("us_accidents").info("cleaning raw_csv")
    try:
        with open_profile_connection(
            settings,
            "csv",
            path,
            arguments.sample_rows,
            arguments.memory_limit_gib,
            arguments.threads,
            arguments.keep_cache,
        ) as connection:
            result = run_cleaning(connection, output_path)
    except MissingColumnsError as error:
        print(f"FAIL  {error}")
        return 1
    written = write_cleaning_outputs(result, path, output_path, arguments.sample_rows, report_dir)

    metadata = result["metadata"]
    print(f"Rows: raw {metadata['raw_rows']}, kept {metadata['rows_kept']}, removed {metadata['rows_removed']}")
    print(f"Validation: {result['validation_status_counts']}")
    print(f"Processed file: {output_path}")
    print(f"Report: {report_dir / 'cleaning_report.md'}")
    print(f"Summary: {report_dir / 'cleaning_summary.json'}")
    print(f"Files written: {len(written)}")
    return 0 if result["validation_status_counts"]["fail"] == 0 else 1


def run_eda_command(settings: Settings, arguments: argparse.Namespace) -> int:
    parquet_path = settings.processed_dir / OUTPUT_FILE_NAME
    report_directory = settings.eda_dir
    figure_directory = settings.figures_dir
    if arguments.sample:
        parquet_path = settings.processed_dir / "sample" / SAMPLE_OUTPUT_FILE_NAME
        report_directory = report_directory / "sample"
        figure_directory = figure_directory / "sample"
    if not parquet_path.is_file():
        print(f"FAIL  processed file not found at {parquet_path}")
        print("Run: python -m us_accidents.cli clean" + (" --sample-rows 200000" if arguments.sample else ""))
        return 1

    logging.getLogger("us_accidents").info("exploratory analysis of %s", parquet_path)
    try:
        with open_processed_connection(settings, parquet_path, arguments.memory_limit_gib, arguments.threads) as connection:
            result = run_eda(connection, figure_directory, not arguments.skip_figures)
    except EdaInputError as error:
        print(f"FAIL  {error}")
        return 1
    written = write_eda_outputs(result, parquet_path, arguments.sample, report_directory, figure_directory)

    print(f"Records analysed: {result['metadata']['records']}")
    print(f"Tables: {result['metadata']['tables']}, insights: {result['metadata']['insights']}, figures: {result['metadata']['figures']}")
    print(f"Report: {report_directory / 'eda_report.md'}")
    print(f"Insights: {report_directory / 'verified_insights.md'}")
    print(f"Summary: {report_directory / 'eda_summary.json'}")
    print(f"Figures: {figure_directory}")
    print(f"Files written: {len(written)}")
    return 0


def run_clear_cache(settings: Settings) -> int:
    cache_path = settings.interim_dir / CACHE_FILE_NAME
    remove_cache_files(cache_path)
    print(f"Removed cache files for: {cache_path}")
    return 0


def add_run_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--sample-rows", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--memory-limit-gib", type=float, default=None)
    parser.add_argument("--threads", type=int, default=None)
    parser.add_argument("--keep-cache", action="store_true")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="us_accidents")
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("check")
    subcommands.add_parser("inventory")
    profile_parser = subcommands.add_parser("profile")
    profile_parser.add_argument("--dataset", choices=["all", "csv", "parquet"], default="all")
    add_run_options(profile_parser)
    audit_parser = subcommands.add_parser("audit")
    audit_parser.add_argument("--dataset", choices=["csv", "parquet"], default="csv")
    add_run_options(audit_parser)
    clean_parser = subcommands.add_parser("clean")
    add_run_options(clean_parser)
    eda_parser = subcommands.add_parser("eda")
    eda_parser.add_argument("--sample", action="store_true")
    eda_parser.add_argument("--skip-figures", action="store_true")
    eda_parser.add_argument("--memory-limit-gib", type=float, default=None)
    eda_parser.add_argument("--threads", type=int, default=None)
    subcommands.add_parser("clear-cache")
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    settings = load_settings()
    if getattr(arguments, "memory_limit_gib", None) is None:
        arguments.memory_limit_gib = settings.duckdb_memory_limit_gib
    if getattr(arguments, "threads", None) is None:
        arguments.threads = settings.duckdb_threads
    if arguments.command == "check":
        return run_check(settings)
    if arguments.command == "inventory":
        return run_inventory(settings)
    if arguments.command == "profile":
        return run_profile(settings, arguments)
    if arguments.command == "audit":
        return run_audit_command(settings, arguments)
    if arguments.command == "clean":
        return run_clean_command(settings, arguments)
    if arguments.command == "eda":
        return run_eda_command(settings, arguments)
    if arguments.command == "clear-cache":
        return run_clear_cache(settings)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
