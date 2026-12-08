import os
from datetime import date
from pathlib import Path

import duckdb

from us_accidents.ml import feature_policy as policy

SPLIT_NAMES = ("train", "validation", "test")

DERIVED_EXPRESSIONS = {
    "State_County": "CASE WHEN \"State\" IS NULL OR \"County\" IS NULL THEN NULL ELSE \"State\" || '|' || \"County\" END",
    "State_City": "CASE WHEN \"State\" IS NULL OR \"City\" IS NULL THEN NULL ELSE \"State\" || '|' || \"City\" END",
}


def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def quote_literal(text):
    return "'" + text.replace("'", "''") + "'"


def path_literal(path):
    return quote_literal(Path(path).as_posix())


def parse_cutoff(text):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as error:
        raise ValueError(f"Cutoff must be an ISO date such as 2021-01-01, got: {text}") from error


def validate_cutoffs(train_end, validation_end):
    first = parse_cutoff(train_end)
    second = parse_cutoff(validation_end)
    if first >= second:
        raise ValueError("train_end must be earlier than validation_end")
    return first, second


def connect(memory_limit_gib=None, threads=None, temp_directory=None):
    connection = duckdb.connect(database=":memory:")
    if memory_limit_gib is not None:
        connection.execute(f"SET memory_limit='{memory_limit_gib}GiB'")
    if threads is not None:
        connection.execute(f"SET threads={int(threads)}")
    if temp_directory is not None:
        Path(temp_directory).mkdir(parents=True, exist_ok=True)
        connection.execute(f"SET temp_directory={path_literal(temp_directory)}")
    return connection


def read_input_columns(connection, input_path):
    rows = connection.execute(f"DESCRIBE SELECT * FROM read_parquet({path_literal(input_path)})").fetchall()
    return [row[0] for row in rows]


def find_missing_required_columns(input_columns):
    required = set(policy.source_feature_columns()) | set(policy.derived_source_columns())
    required |= {"ID", "Source", "Severity", "Start_Time", "Year", "Flag_Same_Event_Other_ID"}
    return sorted(required - set(input_columns))


def find_uncataloged_columns(input_columns):
    return sorted(set(input_columns) - set(policy.catalog_columns()))


def split_expression(train_end, validation_end):
    return (
        f"CASE WHEN \"Start_Time\" < TIMESTAMP '{train_end} 00:00:00' THEN 'train' "
        f"WHEN \"Start_Time\" < TIMESTAMP '{validation_end} 00:00:00' THEN 'validation' "
        "ELSE 'test' END"
    )


def feature_select_line(name):
    if name in DERIVED_EXPRESSIONS:
        return f"{DERIVED_EXPRESSIONS[name]} AS {quote_identifier(name)}"
    return quote_identifier(name)


def build_select_sql(input_path, train_end, validation_end):
    train_end, validation_end = validate_cutoffs(train_end, validation_end)
    leading_lines = [
        f"\"ID\" AS {policy.ID_COLUMN}",
        f"\"Start_Time\" AS {policy.START_TIME_COLUMN}",
        f"\"Year\" AS {policy.YEAR_COLUMN}",
        f"\"Source\" AS {policy.SOURCE_COLUMN}",
        f"\"Flag_Same_Event_Other_ID\" AS {policy.SAME_EVENT_COLUMN}",
        f"{split_expression(train_end, validation_end)} AS {policy.SPLIT_COLUMN}",
        f"\"Severity\" AS {policy.TARGET_COLUMN}",
    ]
    feature_lines = [feature_select_line(name) for name in policy.dataset_feature_columns()]
    select_list = ",\n    ".join(leading_lines + feature_lines)
    return (
        f"SELECT\n    {select_list}\n"
        f"FROM read_parquet({path_literal(input_path)})\n"
        f"ORDER BY {policy.START_TIME_COLUMN}, {policy.ID_COLUMN}"
    )


def write_dataset(connection, select_sql, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    partial_path = output_path.with_name(output_path.name + ".partial")
    try:
        connection.execute(f"COPY ({select_sql}) TO {path_literal(partial_path)} (FORMAT PARQUET, COMPRESSION ZSTD)")
        os.replace(partial_path, output_path)
    finally:
        if partial_path.exists():
            partial_path.unlink()


def build_ml_dataset(connection, input_path, output_path, train_end, validation_end):
    select_sql = build_select_sql(input_path, train_end, validation_end)
    write_dataset(connection, select_sql, output_path)


def register_dataset_view(connection, dataset_path):
    connection.execute(f"CREATE OR REPLACE VIEW ml AS SELECT * FROM read_parquet({path_literal(dataset_path)})")
