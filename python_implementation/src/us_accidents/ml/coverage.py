import pandas as pd

from us_accidents.ml import feature_policy as policy
from us_accidents.ml.dataset import SPLIT_NAMES, quote_identifier
from us_accidents.ml.progress import silent_step

CLASS_VALUES = (1, 2, 3, 4)
MIN_CLASS_RECORDS = 1000

CANDIDATE_CUTOFFS = (
    ("2019-01-01", "2020-01-01"),
    ("2020-01-01", "2021-01-01"),
    ("2020-07-01", "2021-07-01"),
    ("2021-01-01", "2022-01-01"),
    ("2021-07-01", "2022-07-01"),
    ("2022-01-01", "2022-07-01"),
)

SPLIT_ORDER_SQL = f"CASE {policy.SPLIT_COLUMN} WHEN 'train' THEN 1 WHEN 'validation' THEN 2 ELSE 3 END"


def class_count_sql():
    return ",\n    ".join(
        f"count(*) FILTER (WHERE {policy.TARGET_COLUMN} = {value}) AS severity_{value}" for value in CLASS_VALUES
    )


def add_class_shares(frame):
    frame = frame.copy()
    for value in CLASS_VALUES:
        frame[f"severity_{value}_pct"] = (100.0 * frame[f"severity_{value}"] / frame["records"]).round(4)
    return frame


def split_summary(connection):
    frame = connection.execute(
        f"""
SELECT
    {policy.SPLIT_COLUMN} AS split,
    count(*) AS records,
    min({policy.START_TIME_COLUMN}) AS first_start,
    max({policy.START_TIME_COLUMN}) AS last_start,
    {class_count_sql()},
    round(100.0 * count(*) FILTER (WHERE {policy.TARGET_COLUMN} >= 3) / count(*), 4) AS severity_3_4_pct,
    count(*) FILTER (WHERE {policy.SAME_EVENT_COLUMN}) AS same_event_flagged,
    round(100.0 * count(*) FILTER (WHERE {policy.SAME_EVENT_COLUMN}) / count(*), 4) AS same_event_pct
FROM ml
GROUP BY {policy.SPLIT_COLUMN}
ORDER BY {SPLIT_ORDER_SQL}
"""
    ).df()
    return add_class_shares(frame)


def class_by_group(connection, group_column, output_name):
    frame = connection.execute(
        f"""
SELECT
    {policy.SPLIT_COLUMN} AS split,
    {group_column} AS {output_name},
    count(*) AS records,
    {class_count_sql()}
FROM ml
GROUP BY {policy.SPLIT_COLUMN}, {group_column}
ORDER BY {SPLIT_ORDER_SQL}, {group_column}
"""
    ).df()
    return add_class_shares(frame)


def monthly_severity_counts(connection):
    return connection.execute(
        f"""
SELECT
    date_trunc('month', {policy.START_TIME_COLUMN}) AS month_start,
    count(*) AS records,
    {class_count_sql()}
FROM ml
GROUP BY 1
ORDER BY 1
"""
    ).df()


def candidate_cutoff_table(monthly, selected):
    pairs = list(CANDIDATE_CUTOFFS)
    if tuple(selected) not in pairs:
        pairs.append(tuple(selected))
    months = pd.to_datetime(monthly["month_start"])
    class_columns = [f"severity_{value}" for value in CLASS_VALUES]
    rows = []
    for train_end, validation_end in pairs:
        first = pd.Timestamp(train_end)
        second = pd.Timestamp(validation_end)
        masks = {
            "train": months < first,
            "validation": (months >= first) & (months < second),
            "test": months >= second,
        }
        month_aligned = first.day == 1 and second.day == 1
        for split_name, mask in masks.items():
            counts = monthly.loc[mask, class_columns].sum()
            below_minimum = [str(value) for value in CLASS_VALUES if counts[f"severity_{value}"] < MIN_CLASS_RECORDS]
            row = {
                "train_end": train_end,
                "validation_end": validation_end,
                "selected": (train_end, validation_end) == tuple(selected),
                "month_aligned": month_aligned,
                "split": split_name,
                "records": int(monthly.loc[mask, "records"].sum()),
            }
            for column in class_columns:
                row[column] = int(counts[column])
            row["min_class_records"] = int(counts.min())
            row["classes_below_minimum"] = ";".join(below_minimum)
            rows.append(row)
    return pd.DataFrame(rows)


def feature_summary_by_split(connection):
    frames = []
    for entry in policy.entries_for("full_candidate"):
        if entry.kind not in (policy.KIND_NUMERIC, policy.KIND_BOOLEAN):
            continue
        name = quote_identifier(entry.column)
        value = f"CAST({name} AS DOUBLE)"
        frame = connection.execute(
            f"""
SELECT
    {policy.SPLIT_COLUMN} AS split,
    count(*) AS records,
    count({name}) AS non_null,
    round(100.0 * (count(*) - count({name})) / count(*), 4) AS missing_pct,
    avg({value}) AS mean,
    stddev_pop({value}) AS std,
    quantile_cont({value}, 0.5) AS median
FROM ml
GROUP BY {policy.SPLIT_COLUMN}
ORDER BY {SPLIT_ORDER_SQL}
"""
        ).df()
        frame.insert(0, "kind", entry.kind)
        frame.insert(0, "feature", entry.column)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def categorical_share_by_split(connection):
    frames = []
    for entry in policy.entries_for("full_candidate"):
        if entry.kind != policy.KIND_CATEGORICAL:
            continue
        name = quote_identifier(entry.column)
        frame = connection.execute(
            f"""
SELECT
    COALESCE(CAST({name} AS VARCHAR), '<null>') AS category,
    {policy.SPLIT_COLUMN} AS split,
    count(*) AS records
FROM ml
GROUP BY 1, 2
"""
        ).df()
        totals = frame.groupby("split")["records"].transform("sum")
        frame["share_pct"] = (100.0 * frame["records"] / totals).round(4)
        frame.insert(0, "feature", entry.column)
        frame["split_order"] = frame["split"].map({name: index for index, name in enumerate(SPLIT_NAMES)})
        frame = frame.sort_values(["split_order", "records"], ascending=[True, False]).drop(columns="split_order")
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def unseen_categories(connection):
    rows = []
    for entry in policy.entries_for("full_candidate"):
        if entry.kind not in (policy.KIND_CATEGORICAL, policy.KIND_HIGH_CARDINALITY):
            continue
        name = quote_identifier(entry.column)
        frame = connection.execute(
            f"""
WITH train_values AS (
    SELECT DISTINCT {name} AS value FROM ml WHERE {policy.SPLIT_COLUMN} = 'train' AND {name} IS NOT NULL
)
SELECT
    ml.{policy.SPLIT_COLUMN} AS split,
    count(*) FILTER (WHERE ml.{name} IS NOT NULL) AS non_null_rows,
    count(*) FILTER (WHERE ml.{name} IS NOT NULL AND train_values.value IS NULL) AS unseen_rows,
    count(DISTINCT CASE WHEN train_values.value IS NULL THEN ml.{name} END) AS unseen_categories
FROM ml
LEFT JOIN train_values ON ml.{name} = train_values.value
WHERE ml.{policy.SPLIT_COLUMN} IN ('validation', 'test')
GROUP BY ml.{policy.SPLIT_COLUMN}
"""
        ).df()
        for record in frame.to_dict("records"):
            rows.append(
                {
                    "feature": entry.column,
                    "kind": entry.kind,
                    "split": record["split"],
                    "non_null_rows": int(record["non_null_rows"]),
                    "unseen_rows": int(record["unseen_rows"]),
                    "unseen_categories": int(record["unseen_categories"]),
                    "unseen_row_pct": round(100.0 * record["unseen_rows"] / max(record["non_null_rows"], 1), 4),
                }
            )
    return pd.DataFrame(rows)


def build_coverage_tables(connection, selected_cutoffs, step=silent_step):
    monthly = step("monthly severity counts", lambda: monthly_severity_counts(connection))
    tables = {
        "split_summary": step("split summary", lambda: split_summary(connection)),
        "class_by_split_source": step("class by split and source", lambda: class_by_group(connection, policy.SOURCE_COLUMN, "source")),
        "class_by_split_year": step("class by split and year", lambda: class_by_group(connection, policy.YEAR_COLUMN, "year")),
        "monthly_severity_counts": monthly,
        "candidate_cutoffs": candidate_cutoff_table(monthly, selected_cutoffs),
        "feature_summary_by_split": step("feature summary by split", lambda: feature_summary_by_split(connection)),
        "categorical_share_by_split": step("categorical shares by split", lambda: categorical_share_by_split(connection)),
        "unseen_categories": step("unseen categories", lambda: unseen_categories(connection)),
    }
    return tables
