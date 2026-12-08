from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import duckdb
import psutil

from us_accidents.config import Settings

BYTES_PER_MIB = 1024**2
CACHE_FILE_NAME = "profile_cache_raw_csv.duckdb"
MEMORY_SHARE = 0.6
MINIMUM_MEMORY_MIB = 2048


def sql_path(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def csv_query(path: Path) -> str:
    return f"SELECT * FROM read_csv('{sql_path(path)}', header=true, all_varchar=true, sample_size=20000)"


def parquet_query(path: Path) -> str:
    return f"SELECT * FROM read_parquet('{sql_path(path)}')"


def default_memory_limit_mib() -> int:
    available_mib = psutil.virtual_memory().available // BYTES_PER_MIB
    return max(MINIMUM_MEMORY_MIB, int(available_mib * MEMORY_SHARE))


def file_signature(path: Path) -> tuple[int, int]:
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns


def cache_matches(connection: duckdb.DuckDBPyConnection, path: Path) -> bool:
    try:
        row = connection.execute("SELECT size_bytes, mtime_ns FROM cache_info").fetchone()
    except duckdb.Error:
        return False
    return row is not None and tuple(row) == file_signature(path)


def remove_cache_files(cache_path: Path) -> None:
    for suffix in ("", ".wal"):
        cache_path.with_name(cache_path.name + suffix).unlink(missing_ok=True)


def configure_connection(
    connection: duckdb.DuckDBPyConnection,
    temp_directory: Path,
    memory_limit_gib: float | None,
    threads: int | None,
    preserve_insertion_order: bool,
) -> None:
    temp_directory.mkdir(parents=True, exist_ok=True)
    if memory_limit_gib is None:
        memory_limit_mib = default_memory_limit_mib()
    else:
        memory_limit_mib = int(memory_limit_gib * 1024)
    connection.execute(f"SET memory_limit='{memory_limit_mib}MiB'")
    connection.execute(f"SET temp_directory='{sql_path(temp_directory)}'")
    connection.execute(f"SET preserve_insertion_order={'true' if preserve_insertion_order else 'false'}")
    if threads is not None:
        connection.execute(f"SET threads={int(threads)}")


@contextmanager
def open_profile_connection(
    settings: Settings,
    kind: str,
    path: Path,
    sample_rows: int | None,
    memory_limit_gib: float | None,
    threads: int | None,
    keep_cache: bool = False,
) -> Iterator[duckdb.DuckDBPyConnection]:
    settings.interim_dir.mkdir(parents=True, exist_ok=True)
    cache_path: Path | None = None
    cache_reused = False
    if kind == "csv" and sample_rows is None:
        cache_path = settings.interim_dir / CACHE_FILE_NAME
        connection = None
        if keep_cache and cache_path.exists():
            connection = duckdb.connect(str(cache_path))
            cache_reused = cache_matches(connection, path)
            if not cache_reused:
                connection.close()
                connection = None
        if connection is None:
            remove_cache_files(cache_path)
            connection = duckdb.connect(str(cache_path))
    else:
        connection = duckdb.connect(":memory:")
    try:
        configure_connection(
            connection,
            settings.interim_dir / "duckdb_tmp",
            memory_limit_gib,
            threads,
            preserve_insertion_order=sample_rows is not None,
        )
        query = csv_query(path) if kind == "csv" else parquet_query(path)
        if sample_rows is not None:
            query = f"{query} LIMIT {int(sample_rows)}"
        if cache_path is not None and not cache_reused:
            connection.execute(f"CREATE TABLE source AS {query}")
            size_bytes, mtime_ns = file_signature(path)
            connection.execute(f"CREATE TABLE cache_info AS SELECT {size_bytes} AS size_bytes, {mtime_ns} AS mtime_ns")
        elif cache_path is None:
            connection.execute(f"CREATE VIEW source AS {query}")
        yield connection
    finally:
        connection.close()
        if cache_path is not None and not keep_cache:
            remove_cache_files(cache_path)
