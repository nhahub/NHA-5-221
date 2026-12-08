import numpy as np
import pandas as pd

from us_accidents.ml import feature_policy as policy
from us_accidents.ml.dataset import quote_identifier
from us_accidents.ml.progress import silent_step

REVIEW_THRESHOLD = 0.30

GROUPINGS = (
    ("source", policy.SOURCE_COLUMN),
    ("year", policy.YEAR_COLUMN),
    ("severity", policy.TARGET_COLUMN),
)

SCREEN_COLUMNS = [
    "feature",
    "kind",
    "group",
    "vs_source",
    "vs_year",
    "vs_severity",
    "missingness_vs_source",
    "missingness_vs_year",
    "review_reasons",
]


def cramers_v_corrected(table):
    table = np.asarray(table, dtype=float)
    if table.ndim != 2 or table.size == 0:
        return 0.0
    table = table[table.sum(axis=1) > 0][:, table.sum(axis=0) > 0]
    rows, columns = table.shape
    total = table.sum()
    if rows < 2 or columns < 2 or total <= 1:
        return 0.0
    row_sums = table.sum(axis=1, keepdims=True)
    column_sums = table.sum(axis=0, keepdims=True)
    expected = row_sums @ column_sums / total
    chi_square = float(((table - expected) ** 2 / expected).sum())
    phi_square = chi_square / total
    phi_corrected = max(0.0, phi_square - (columns - 1) * (rows - 1) / (total - 1))
    rows_corrected = rows - (rows - 1) ** 2 / (total - 1)
    columns_corrected = columns - (columns - 1) ** 2 / (total - 1)
    denominator = min(columns_corrected - 1, rows_corrected - 1)
    if denominator <= 0:
        return 0.0
    return float(np.sqrt(phi_corrected / denominator))


def eta_squared(group_stats):
    counts = group_stats["n"].to_numpy(dtype=float)
    sums = group_stats["total"].to_numpy(dtype=float)
    squares = group_stats["total_sq"].to_numpy(dtype=float)
    total_count = counts.sum()
    if total_count <= 1:
        return 0.0
    total_sum = sums.sum()
    sum_of_squares_total = squares.sum() - total_sum**2 / total_count
    if sum_of_squares_total <= 1e-12:
        return 0.0
    present = counts > 0
    sum_of_squares_between = (sums[present] ** 2 / counts[present]).sum() - total_sum**2 / total_count
    return float(min(1.0, max(0.0, sum_of_squares_between / sum_of_squares_total)))


def categorical_association(cells, group_column):
    table = cells.groupby(["value", group_column])["records"].sum().unstack(fill_value=0)
    return cramers_v_corrected(table.to_numpy(dtype=float))


def numeric_association(cells, group_column):
    stats = cells.groupby(group_column)[["n", "total", "total_sq"]].sum()
    return eta_squared(stats)


def missingness_association(cells, group_column):
    stats = cells.groupby(group_column)[["n", "null_records"]].sum()
    return cramers_v_corrected(stats.to_numpy(dtype=float))


def categorical_cells(connection, entry):
    name = quote_identifier(entry.column)
    return connection.execute(
        f"""
SELECT
    COALESCE(CAST({name} AS VARCHAR), '<null>') AS value,
    {policy.SOURCE_COLUMN},
    {policy.YEAR_COLUMN},
    {policy.TARGET_COLUMN},
    count(*) AS records
FROM ml
WHERE {policy.SPLIT_COLUMN} = 'train'
GROUP BY ALL
"""
    ).df()


def numeric_cells(connection, entry):
    name = quote_identifier(entry.column)
    value = f"CAST({name} AS DOUBLE)"
    frame = connection.execute(
        f"""
SELECT
    {policy.SOURCE_COLUMN},
    {policy.YEAR_COLUMN},
    {policy.TARGET_COLUMN},
    count({name}) AS n,
    sum({value}) AS total,
    sum({value} * {value}) AS total_sq,
    count(*) - count({name}) AS null_records
FROM ml
WHERE {policy.SPLIT_COLUMN} = 'train'
GROUP BY ALL
"""
    ).df()
    return frame.fillna({"total": 0.0, "total_sq": 0.0})


def review_reasons(row):
    reasons = []
    if max(row["vs_source"], row["missingness_vs_source"]) >= REVIEW_THRESHOLD:
        reasons.append("source_proxy")
    if max(row["vs_year"], row["missingness_vs_year"]) >= REVIEW_THRESHOLD:
        reasons.append("year_proxy")
    return ";".join(reasons)


def screen_entry(connection, entry):
    row = {
        "feature": entry.column,
        "kind": entry.kind,
        "group": entry.group,
        "missingness_vs_source": 0.0,
        "missingness_vs_year": 0.0,
    }
    if entry.kind == policy.KIND_NUMERIC:
        cells = numeric_cells(connection, entry)
        for label, column in GROUPINGS:
            row[f"vs_{label}"] = numeric_association(cells, column)
        row["missingness_vs_source"] = missingness_association(cells, policy.SOURCE_COLUMN)
        row["missingness_vs_year"] = missingness_association(cells, policy.YEAR_COLUMN)
    else:
        cells = categorical_cells(connection, entry)
        for label, column in GROUPINGS:
            row[f"vs_{label}"] = categorical_association(cells, column)
    row["review_reasons"] = review_reasons(row)
    return row


def source_proxy_screen(connection, step=silent_step):
    rows = []
    for entry in policy.entries_for("full_candidate"):
        rows.append(step(f"association screen {entry.column}", lambda entry=entry: screen_entry(connection, entry)))
    frame = pd.DataFrame(rows, columns=SCREEN_COLUMNS)
    numeric_columns = [column for column in SCREEN_COLUMNS if column.startswith(("vs_", "missingness_"))]
    frame[numeric_columns] = frame[numeric_columns].round(4)
    return frame.sort_values("vs_source", ascending=False).reset_index(drop=True)
