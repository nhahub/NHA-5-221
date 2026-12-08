import math
from pathlib import Path

import duckdb
import pandas as pd

from us_accidents.training.contract import (
    CLASS_LABELS,
    GEO_KEYS,
    METADATA_COLUMNS,
    SOURCE_FEATURE,
    SPLIT_NAMES,
    DatasetContract,
)

HASH_RANGE = 1_000_000


def quote_name(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def quote_text(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def feature_expression(name: str) -> str:
    if name == SOURCE_FEATURE:
        return f"{quote_name('Source')} AS {quote_name(name)}"
    if name in GEO_KEYS:
        first, second = (quote_name(part) for part in GEO_KEYS[name])
        return f"{first} || ' | ' || {second} AS {quote_name(name)}"
    return quote_name(name)


def split_condition(split: str, contract: DatasetContract) -> str:
    start = quote_name("Start_Time")
    train_end = f"TIMESTAMP {quote_text(contract.train_end)}"
    validation_end = f"TIMESTAMP {quote_text(contract.validation_end)}"
    conditions = {
        "train": f"{start} < {train_end}",
        "validation": f"{start} >= {train_end} AND {start} < {validation_end}",
        "test": f"{start} >= {validation_end}",
    }
    return conditions[split]


class AccidentData:
    def __init__(self, parquet_path: Path, contract: DatasetContract, memory_limit_gib: float):
        self.contract = contract
        self.connection = duckdb.connect()
        self.connection.execute(f"SET memory_limit = '{memory_limit_gib}GB'")
        self.source = f"read_parquet({quote_text(parquet_path.as_posix())})"

    def close(self) -> None:
        self.connection.close()

    def split_counts(self) -> dict:
        class_columns = ", ".join(
            f"count(*) FILTER (WHERE Severity = {label}) AS class_{label}" for label in CLASS_LABELS
        )
        counts = {}
        for split in SPLIT_NAMES:
            row = self.connection.execute(
                f"SELECT count(*), {class_columns} FROM {self.source} "
                f"WHERE {split_condition(split, self.contract)}"
            ).fetchone()
            counts[split] = {"records": row[0], **dict(zip(CLASS_LABELS, row[1:]))}
        return counts

    def select(self, split: str, features: list, extra_condition: str) -> pd.DataFrame:
        columns = [quote_name(name) for name in METADATA_COLUMNS]
        columns += [feature_expression(name) for name in features if name not in METADATA_COLUMNS]
        query = (
            f"SELECT {', '.join(columns)} FROM {self.source} "
            f"WHERE {split_condition(split, self.contract)} AND {extra_condition} "
            f"ORDER BY {quote_name('ID')}"
        )
        return self.connection.execute(query).df()

    def sample_condition(self, split: str, row_limit: int, seed: int) -> str:
        total = self.contract.split_counts[split]["records"]
        if row_limit <= 0 or row_limit >= total:
            return "TRUE"
        threshold = max(1, round(HASH_RANGE * row_limit / total))
        return f"hash(ID || {quote_text(str(seed))}) % {HASH_RANGE} < {threshold}"

    def sample(self, split: str, features: list, row_limit: int, seed: int) -> pd.DataFrame:
        return self.select(split, features, self.sample_condition(split, row_limit, seed))

    def chunks(self, split: str, features: list, row_limit: int, chunk_rows: int, seed: int):
        total = self.contract.split_counts[split]["records"]
        expected = total if row_limit <= 0 else min(row_limit, total)
        chunk_count = max(1, math.ceil(expected / chunk_rows))
        sampled = self.sample_condition(split, row_limit, seed)
        for index in range(chunk_count):
            frame = self.select(split, features, f"{sampled} AND hash(ID) % {chunk_count} = {index}")
            if len(frame):
                yield frame
