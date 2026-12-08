import logging
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import duckdb
import pandas as pd

from us_accidents.config import Settings
from us_accidents.data.sources import configure_connection, sql_path
from us_accidents.eda.figures import FigureRecord, render_figures
from us_accidents.eda.insights import Insight, build_insights
from us_accidents.eda.queries import REQUIRED_COLUMNS, VIEW_NAME, build_queries
from us_accidents.eda.relationships import association_table, correlation_table

LOGGER = logging.getLogger("us_accidents")


class EdaInputError(Exception):
    pass


@contextmanager
def open_processed_connection(
    settings: Settings,
    parquet_path: Path,
    memory_limit_gib: float | None,
    threads: int | None,
) -> Iterator[duckdb.DuckDBPyConnection]:
    connection = duckdb.connect(":memory:")
    try:
        configure_connection(
            connection,
            settings.interim_dir / "duckdb_tmp",
            memory_limit_gib,
            threads,
            preserve_insertion_order=False,
        )
        connection.execute(f"CREATE VIEW {VIEW_NAME} AS SELECT * FROM read_parquet('{sql_path(parquet_path)}')")
        yield connection
    finally:
        connection.close()


def ensure_columns(connection: duckdb.DuckDBPyConnection) -> None:
    available = {row[0] for row in connection.execute(f"DESCRIBE {VIEW_NAME}").fetchall()}
    missing = [name for name in REQUIRED_COLUMNS if name not in available]
    if missing:
        raise EdaInputError("processed file lacks columns: " + ", ".join(missing))


def timed(label: str, action):
    started = time.perf_counter()
    result = action()
    LOGGER.info("%s finished in %.1fs", label, time.perf_counter() - started)
    return result


def build_tables(connection: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    tables: dict[str, pd.DataFrame] = {}
    for name, sql in build_queries().items():
        tables[name] = timed(f"table {name}", lambda sql=sql: connection.execute(sql).df())
    tables["severity_association"] = timed("severity association", lambda: association_table(connection))
    tables["numeric_correlation"] = timed("numeric correlation", lambda: correlation_table(connection))
    return tables


def run_eda(connection: duckdb.DuckDBPyConnection, figure_directory: Path, include_figures: bool) -> dict:
    started = time.perf_counter()
    ensure_columns(connection)
    record_count = connection.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0]
    if record_count == 0:
        raise EdaInputError("processed file contains no rows")
    LOGGER.info("processed rows: %d", record_count)
    tables = build_tables(connection)
    insights: list[Insight] = build_insights(tables)
    LOGGER.info("verified insights built: %d", len(insights))
    figures: list[FigureRecord] = []
    if include_figures:
        figures = timed("figures", lambda: render_figures(tables, figure_directory))
    return {
        "metadata": {
            "records": int(record_count),
            "tables": len(tables),
            "insights": len(insights),
            "figures": len(figures),
            "elapsed_seconds": round(time.perf_counter() - started, 1),
        },
        "tables": tables,
        "insights": insights,
        "figures": figures,
    }
