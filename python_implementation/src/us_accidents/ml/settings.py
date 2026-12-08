import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

MEMORY_LIMIT_VARIABLE = "US_ACCIDENTS_DUCKDB_MEMORY_GIB"
DEFAULT_TRAIN_END = "2021-01-01"
DEFAULT_VALIDATION_END = "2022-01-01"


@dataclass(frozen=True)
class MlPaths:
    root: Path
    input_parquet: Path
    dataset_parquet: Path
    report_directory: Path
    temp_directory: Path


def find_project_root(start=None):
    current = Path(start or Path.cwd()).resolve()
    for candidate in [current] + list(current.parents):
        if (candidate / "pyproject.toml").is_file():
            return candidate
    return current


def resolve_paths(root_override=None, input_override=None):
    root = Path(root_override).resolve() if root_override else find_project_root()
    load_dotenv(root / ".env")
    input_parquet = Path(input_override) if input_override else root / "data" / "processed" / "us_accidents_clean.parquet"
    return MlPaths(
        root=root,
        input_parquet=input_parquet,
        dataset_parquet=root / "data" / "processed" / "ml" / "ml_dataset.parquet",
        report_directory=root / "reports" / "ml_dataset",
        temp_directory=root / "data" / "interim" / "duckdb_tmp",
    )


def read_memory_limit_gib(argument_value=None):
    if argument_value is not None:
        return validate_memory_limit(argument_value)
    text = os.environ.get(MEMORY_LIMIT_VARIABLE, "").strip()
    if not text:
        return None
    return validate_memory_limit(float(text))


def validate_memory_limit(value):
    number = float(value)
    if number <= 0:
        raise ValueError("Memory limit must be a positive number of GiB")
    return int(number) if number == int(number) else number


def missing_input_message(input_parquet):
    return (
        f"Cleaned Parquet not found: {input_parquet}\n"
        "Create it from your raw CSV first with: python -m us_accidents.cli clean\n"
        "The Milestone 3 cleaning step writes data\\processed\\us_accidents_clean.parquet."
    )
