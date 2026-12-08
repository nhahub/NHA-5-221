import duckdb

from us_accidents.api.errors import unavailable
from us_accidents.api.settings import ApiSettings
from us_accidents.training.contract import CLASS_LABELS
from us_accidents.training.data import quote_text

GROUPS = {
    "year": ('CAST("Year" AS VARCHAR)', 'min("Year")'),
    "month": ('CAST("Month" AS VARCHAR)', 'min("Month")'),
    "weekday": ('"Day_Name"', 'min("DayOfWeek")'),
    "hour": ('CAST("Hour" AS VARCHAR)', 'min("Hour")'),
    "severity": ('CAST("Severity" AS VARCHAR)', 'min("Severity")'),
    "time_of_day": ('"Time_Of_Day"', "-count(*)"),
    "state": ('"State"', "-count(*)"),
    "city": ('"City" || \', \' || "State"', "-count(*)"),
    "timezone": ('"Timezone"', "-count(*)"),
    "weather": ('"Weather_Bucket"', "-count(*)"),
    "source": ('"Source"', "-count(*)"),
}
FILTER_COLUMNS = {"year": '"Year"', "state": '"State"', "severity": '"Severity"'}
COUNT_NOTE = (
    "These are counts of recorded accidents in the selected data. They are not risk or rates, "
    "and changes can reflect data collection."
)
GRID_DECIMALS = 0


def filter_clause(filters: dict) -> tuple:
    conditions, parameters = [], []
    for name, value in filters.items():
        conditions.append(f"{FILTER_COLUMNS[name]} = ?")
        parameters.append(value)
    return " AND ".join(conditions) or "TRUE", parameters


class AnalyticsService:
    def __init__(self, settings: ApiSettings):
        if not settings.parquet_path.is_file():
            raise unavailable("The cleaned dataset was not found. Run python -m us_accidents.cli clean.")
        self.connection = duckdb.connect()
        self.connection.execute(f"SET memory_limit = '{settings.memory_limit_gib}GB'")
        self.source = f"read_parquet({quote_text(settings.parquet_path.as_posix())})"

    def query(self, sql: str, parameters: list) -> list:
        cursor = self.connection.cursor()
        try:
            return cursor.execute(sql, parameters).fetchall()
        finally:
            cursor.close()

    def coverage(self, filters: dict) -> tuple:
        condition, parameters = filter_clause(filters)
        return self.query(
            f'SELECT count(*), CAST(min("Start_Time") AS VARCHAR), CAST(max("Start_Time") AS VARCHAR) '
            f"FROM {self.source} WHERE {condition}",
            parameters,
        )[0]

    def counts(self, group_by: str, filters: dict, limit: int) -> dict:
        key, order = GROUPS[group_by]
        condition, parameters = filter_clause(filters)
        class_columns = ", ".join(f'count(*) FILTER (WHERE "Severity" = {label})' for label in CLASS_LABELS)
        rows = self.query(
            f"SELECT coalesce({key}, 'Missing') AS group_key, count(*), {class_columns}, count(*) OVER () "
            f"FROM {self.source} WHERE {condition} GROUP BY group_key ORDER BY {order}, group_key LIMIT ?",
            [*parameters, limit],
        )
        denominator, first_record, last_record = self.coverage(filters)
        return {
            "group_by": group_by,
            "filters": filters,
            "denominator": denominator,
            "first_record": first_record,
            "last_record": last_record,
            "total_groups": rows[0][-1] if rows else 0,
            "rows": [
                {
                    "key": row[0],
                    "records": row[1],
                    "share": row[1] / denominator,
                    **{f"severity_{label}": row[1 + label] for label in CLASS_LABELS},
                }
                for row in rows
            ],
            "note": COUNT_NOTE,
        }

    def overview(self, filters: dict) -> dict:
        condition, parameters = filter_clause(filters)
        records, states, cities, high = self.query(
            f'SELECT count(*), count(DISTINCT "State"), count(DISTINCT ("City", "State")) '
            f'FILTER (WHERE "City" IS NOT NULL), count(*) FILTER (WHERE "Severity" >= 3) '
            f"FROM {self.source} WHERE {condition}",
            parameters,
        )[0]
        _, first_record, last_record = self.coverage(filters)
        return {
            "filters": filters,
            "records": records,
            "states": states,
            "cities": cities,
            "severity_3_4_records": high,
            "severity_3_4_share": high / records if records else None,
            "first_record": first_record,
            "last_record": last_record,
            "note": COUNT_NOTE,
        }

    def geography(self, filters: dict) -> dict:
        condition, parameters = filter_clause(filters)
        rows = self.query(
            f'SELECT round("Start_Lat", {GRID_DECIMALS}) AS latitude, round("Start_Lng", {GRID_DECIMALS}) AS longitude, '
            f"count(*) FROM {self.source} WHERE {condition} GROUP BY latitude, longitude ORDER BY latitude, longitude",
            parameters,
        )
        return {
            "filters": filters,
            "cell_size_degrees": 1,
            "cells": [{"latitude": row[0], "longitude": row[1], "records": row[2]} for row in rows],
            "note": COUNT_NOTE,
        }
