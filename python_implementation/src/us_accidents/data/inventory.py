from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from us_accidents.config import Settings
from us_accidents.data.sources import csv_query
from us_accidents.reporting import write_csv, write_json

BYTES_PER_GIB = 1024**3


def describe_file(path: Path | None) -> dict:
    if path is None:
        return {"configured": False, "path": None, "exists": False, "size_gib": None}
    exists = path.is_file()
    size_gib = round(path.stat().st_size / BYTES_PER_GIB, 3) if exists else None
    return {"configured": True, "path": str(path), "exists": exists, "size_gib": size_gib}


def read_csv_column_names(path: Path) -> list[str]:
    connection = duckdb.connect(":memory:")
    try:
        described = connection.execute(f"DESCRIBE {csv_query(path)}").fetchall()
    finally:
        connection.close()
    return [row[0] for row in described]


def read_parquet_metadata(path: Path) -> dict:
    parquet_file = pq.ParquetFile(path)
    metadata = parquet_file.metadata
    row_group_rows = [metadata.row_group(index).num_rows for index in range(metadata.num_row_groups)]
    compression = metadata.row_group(0).column(0).compression if metadata.num_row_groups else None
    return {
        "rows": metadata.num_rows,
        "column_count": metadata.num_columns,
        "row_groups": metadata.num_row_groups,
        "row_group_rows": row_group_rows,
        "compression": compression,
        "created_by": metadata.created_by,
        "column_types": {field.name: str(field.type) for field in parquet_file.schema_arrow},
    }


def build_schema_comparison(csv_columns: list[str], parquet_types: dict[str, str]) -> list[dict]:
    parquet_only = [name for name in parquet_types if name not in csv_columns]
    rows = []
    for name in [*csv_columns, *parquet_only]:
        rows.append(
            {
                "column": name,
                "in_csv": name in csv_columns,
                "in_parquet": name in parquet_types,
                "parquet_type": parquet_types.get(name),
            }
        )
    return rows


def build_inventory(settings: Settings) -> tuple[dict, list[dict]]:
    csv_file = describe_file(settings.raw_csv_path)
    parquet_file = describe_file(settings.clean_parquet_path)
    inventory: dict = {"raw_csv": csv_file, "clean_parquet": parquet_file}

    csv_columns: list[str] = []
    parquet_types: dict[str, str] = {}
    if csv_file["exists"]:
        csv_columns = read_csv_column_names(settings.raw_csv_path)
        inventory["raw_csv"]["column_count"] = len(csv_columns)
        inventory["raw_csv"]["columns"] = csv_columns
    if parquet_file["exists"]:
        parquet_metadata = read_parquet_metadata(settings.clean_parquet_path)
        parquet_types = parquet_metadata["column_types"]
        inventory["clean_parquet"].update(parquet_metadata)

    comparison: list[dict] = []
    if csv_columns and parquet_types:
        comparison = build_schema_comparison(csv_columns, parquet_types)
        inventory["schema_comparison"] = {
            "in_both": sum(1 for row in comparison if row["in_csv"] and row["in_parquet"]),
            "only_in_csv": [row["column"] for row in comparison if not row["in_parquet"]],
            "only_in_parquet": [row["column"] for row in comparison if not row["in_csv"]],
        }
    return inventory, comparison


def write_inventory(settings: Settings, output_dir: Path) -> list[Path]:
    inventory, comparison = build_inventory(settings)
    written = [write_json(output_dir / "inventory.json", inventory)]
    if comparison:
        written.append(
            write_csv(
                output_dir / "schema_comparison.csv",
                comparison,
                ["column", "in_csv", "in_parquet", "parquet_type"],
            )
        )
    return written
