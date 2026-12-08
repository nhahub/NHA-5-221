import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


@dataclass(frozen=True)
class ApiSettings:
    parquet_path: Path = Path("data/processed/us_accidents_clean.parquet")
    contract_directory: Path = Path("reports/ml_dataset")
    model_directory: Path = Path("artifacts/models")
    evaluation_directory: Path = Path("reports/evaluation")
    report_directory: Path = Path("reports/api")
    memory_limit_gib: float = 3.0
    host: str = "127.0.0.1"
    port: int = 8000
    allowed_origins: tuple = tuple(DEFAULT_ORIGINS.split(","))

    @property
    def profile_path(self) -> Path:
        return self.model_directory / "inference_profile.json"


def environment_settings() -> dict:
    origins = os.environ.get("US_ACCIDENTS_CORS_ORIGINS", DEFAULT_ORIGINS)
    return {
        "host": os.environ.get("US_ACCIDENTS_API_HOST", "127.0.0.1"),
        "port": int(os.environ.get("US_ACCIDENTS_API_PORT", "8000")),
        "allowed_origins": tuple(item.strip() for item in origins.split(",") if item.strip()),
    }
