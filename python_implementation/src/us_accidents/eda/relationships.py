import math

import duckdb
import numpy as np
import pandas as pd

from us_accidents.eda.queries import ASSOCIATION_VARIABLES, CORRELATION_COLUMNS, contingency_sql, correlation_sql


def cramers_v_corrected(counts: np.ndarray) -> dict:
    counts = counts[counts.sum(axis=1) > 0]
    counts = counts[:, counts.sum(axis=0) > 0]
    rows, columns = counts.shape
    total = float(counts.sum())
    if rows < 2 or columns < 2 or total < 2:
        return {"categories": rows, "records": int(total), "chi_square": 0.0, "cramers_v_corrected": 0.0}
    expected = np.outer(counts.sum(axis=1), counts.sum(axis=0)) / total
    chi_square = float(((counts - expected) ** 2 / expected).sum())
    phi_squared = max(0.0, chi_square / total - (rows - 1) * (columns - 1) / (total - 1))
    rows_corrected = rows - (rows - 1) ** 2 / (total - 1)
    columns_corrected = columns - (columns - 1) ** 2 / (total - 1)
    denominator = min(rows_corrected - 1, columns_corrected - 1)
    value = math.sqrt(phi_squared / denominator) if denominator > 0 else 0.0
    return {
        "categories": rows,
        "records": int(total),
        "chi_square": chi_square,
        "cramers_v_corrected": value,
    }


def association_table(connection: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    rows = []
    for variable, (column, role) in ASSOCIATION_VARIABLES.items():
        long_table = connection.execute(contingency_sql(column)).df()
        wide = long_table.pivot_table(index="category", columns="severity", values="records", aggfunc="sum", fill_value=0)
        result = cramers_v_corrected(wide.to_numpy(dtype=float))
        rows.append({"variable": variable, "role": role, **result})
    table = pd.DataFrame(rows)
    return table.sort_values("cramers_v_corrected", ascending=False).reset_index(drop=True)


def correlation_table(connection: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    values = connection.execute(correlation_sql()).df().iloc[0]
    rows = []
    for key, value in values.items():
        left, right = key.split("||")
        rows.append({"variable_a": left, "variable_b": right, "pearson_r": None if pd.isna(value) else float(value)})
    for column in CORRELATION_COLUMNS:
        rows.append({"variable_a": column, "variable_b": column, "pearson_r": 1.0})
    return pd.DataFrame(rows)
