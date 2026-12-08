import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    project_root: Path
    raw_csv_path: Path | None
    clean_parquet_path: Path | None
    interim_dir: Path
    processed_dir: Path
    artifacts_dir: Path
    reports_dir: Path
    duckdb_memory_limit_gib: float | None = None
    duckdb_threads: int | None = None

    @property
    def data_quality_dir(self) -> Path:
        return self.reports_dir / "data_quality"

    @property
    def cleaning_dir(self) -> Path:
        return self.reports_dir / "cleaning"

    @property
    def eda_dir(self) -> Path:
        return self.reports_dir / "eda"

    @property
    def figures_dir(self) -> Path:
        return self.reports_dir / "figures"


def read_environment(project_root: Path) -> dict[str, str]:
    env_file = project_root / ".env"
    values: dict[str, str] = {}
    if env_file.exists():
        for key, value in dotenv_values(env_file).items():
            if value is not None:
                values[key] = value
    values.update(os.environ)
    return values


def resolve_path(value: str, project_root: Path) -> Path:
    path = Path(value.strip())
    if path.is_absolute():
        return path
    return (project_root / path).resolve()


def read_optional_path(environment: dict[str, str], name: str, project_root: Path) -> Path | None:
    value = environment.get(name, "").strip()
    if not value:
        return None
    return resolve_path(value, project_root)


def read_directory(environment: dict[str, str], name: str, default: str, project_root: Path) -> Path:
    value = environment.get(name, "").strip() or default
    return resolve_path(value, project_root)


def read_optional_number(environment: dict[str, str], name: str, kind):
    value = environment.get(name, "").strip()
    if not value:
        return None
    return kind(value)


def load_settings(project_root: Path = PROJECT_ROOT) -> Settings:
    environment = read_environment(project_root)
    return Settings(
        project_root=project_root,
        raw_csv_path=read_optional_path(environment, "US_ACCIDENTS_RAW_CSV", project_root),
        clean_parquet_path=read_optional_path(environment, "US_ACCIDENTS_CLEAN_PARQUET", project_root),
        interim_dir=read_directory(environment, "US_ACCIDENTS_INTERIM_DIR", "data/interim", project_root),
        processed_dir=read_directory(environment, "US_ACCIDENTS_PROCESSED_DIR", "data/processed", project_root),
        artifacts_dir=read_directory(environment, "US_ACCIDENTS_ARTIFACTS_DIR", "artifacts", project_root),
        reports_dir=read_directory(environment, "US_ACCIDENTS_REPORTS_DIR", "reports", project_root),
        duckdb_memory_limit_gib=read_optional_number(environment, "US_ACCIDENTS_DUCKDB_MEMORY_GIB", float),
        duckdb_threads=read_optional_number(environment, "US_ACCIDENTS_DUCKDB_THREADS", int),
    )
