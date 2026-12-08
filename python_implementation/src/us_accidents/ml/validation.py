from us_accidents.ml import feature_policy as policy
from us_accidents.ml.coverage import CLASS_VALUES, MIN_CLASS_RECORDS
from us_accidents.ml.dataset import SPLIT_NAMES, path_literal
from us_accidents.ml.leakage import find_leaking_columns

STATUS_ORDER = {"pass": 0, "info": 1, "warn": 2, "fail": 3}
SINGLE_SOURCE_SHARE_PERCENT = 95.0
UNSEEN_ROW_WARN_PERCENT = 5.0


def make_check(name, status, observed, expected, detail=""):
    return {"check": name, "status": status, "observed": observed, "expected": expected, "detail": detail}


def pass_or_fail(condition):
    return "pass" if condition else "fail"


def scalar(connection, sql):
    return connection.execute(sql).fetchone()[0]


def check_row_count(connection, input_path):
    dataset_rows = scalar(connection, "SELECT count(*) FROM ml")
    input_rows = scalar(connection, f"SELECT count(*) FROM read_parquet({path_literal(input_path)})")
    return make_check("row_count_matches_input", pass_or_fail(dataset_rows == input_rows), dataset_rows, input_rows, "ML dataset rows equal cleaned rows")


def check_target_values(connection):
    invalid = scalar(
        connection,
        f"SELECT count(*) FROM ml WHERE {policy.TARGET_COLUMN} IS NULL OR {policy.TARGET_COLUMN} NOT IN (1, 2, 3, 4)",
    )
    return make_check("target_values_valid", pass_or_fail(invalid == 0), invalid, 0, "Severity must be 1 to 4 in every row")


def check_split_labels(connection):
    invalid = scalar(
        connection,
        f"SELECT count(*) FROM ml WHERE {policy.SPLIT_COLUMN} IS NULL OR {policy.SPLIT_COLUMN} NOT IN ('train', 'validation', 'test')",
    )
    return make_check("split_labels_valid", pass_or_fail(invalid == 0), invalid, 0, "Every row has exactly one split")


def split_bounds(connection):
    frame = connection.execute(
        f"""
SELECT {policy.SPLIT_COLUMN} AS split, count(*) AS records, min({policy.START_TIME_COLUMN}) AS first_start, max({policy.START_TIME_COLUMN}) AS last_start
FROM ml
GROUP BY {policy.SPLIT_COLUMN}
"""
    ).df()
    return {row["split"]: row for row in frame.to_dict("records")}


def check_splits_not_empty(bounds):
    empty = [name for name in SPLIT_NAMES if name not in bounds or bounds[name]["records"] == 0]
    return make_check("splits_not_empty", pass_or_fail(not empty), ";".join(empty) or "none", "none", "Train, validation and test each need records")


def check_split_order(bounds):
    if any(name not in bounds for name in SPLIT_NAMES):
        return make_check("split_order_strict", "fail", "missing split", "train < validation < test", "")
    ordered = bounds["train"]["last_start"] < bounds["validation"]["first_start"] and bounds["validation"]["last_start"] < bounds["test"]["first_start"]
    observed = f"train ends {bounds['train']['last_start']}, validation {bounds['validation']['first_start']} to {bounds['validation']['last_start']}, test starts {bounds['test']['first_start']}"
    return make_check("split_order_strict", pass_or_fail(ordered), observed, "train < validation < test", "No time overlap between splits")


def check_split_cutoffs(bounds, train_end, validation_end):
    if any(name not in bounds for name in SPLIT_NAMES):
        return make_check("split_matches_cutoffs", "fail", "missing split", "", "")
    train_end_text = f"{train_end} 00:00:00"
    validation_end_text = f"{validation_end} 00:00:00"
    correct = (
        str(bounds["train"]["last_start"]) < train_end_text
        and str(bounds["validation"]["first_start"]) >= train_end_text
        and str(bounds["validation"]["last_start"]) < validation_end_text
        and str(bounds["test"]["first_start"]) >= validation_end_text
    )
    return make_check("split_matches_cutoffs", pass_or_fail(correct), f"{train_end} / {validation_end}", "boundaries respected", "Splits follow the configured cutoffs")


def check_unique_ids(connection):
    rows = scalar(connection, "SELECT count(*) FROM ml")
    distinct = scalar(connection, f"SELECT count(DISTINCT {policy.ID_COLUMN}) FROM ml")
    return make_check("ids_unique_across_splits", pass_or_fail(rows == distinct), distinct, rows, "No ID appears twice, so no record sits in two splits")


def check_dataset_columns(dataset_columns):
    expected = policy.dataset_columns()
    missing = sorted(set(expected) - set(dataset_columns))
    extra = sorted(set(dataset_columns) - set(expected))
    detail = f"missing: {missing}; extra: {extra}" if missing or extra else "Columns equal the feature policy"
    return make_check("dataset_columns_match_policy", pass_or_fail(not missing and not extra), len(dataset_columns), len(expected), detail)


def check_no_leakage(dataset_columns):
    candidates = [column for column in dataset_columns if not column.startswith(policy.METADATA_PREFIX) and column != policy.TARGET_COLUMN]
    leaking = find_leaking_columns(candidates)
    return make_check("feature_columns_free_of_leakage", pass_or_fail(not leaking), ";".join(leaking) or "none", "none", "No excluded, post-event, identifier or target-derived column among features")


def check_train_classes(split_summary):
    train = split_summary[split_summary["split"] == "train"]
    if train.empty:
        return make_check("all_classes_in_train", "fail", "no train rows", "classes 1 to 4", "")
    absent = [str(value) for value in CLASS_VALUES if int(train.iloc[0][f"severity_{value}"]) == 0]
    return make_check("all_classes_in_train", pass_or_fail(not absent), ";".join(absent) or "all present", "all present", "Every class must exist in the training split")


def check_class_minimums(split_summary):
    checks = []
    for split_name in SPLIT_NAMES:
        frame = split_summary[split_summary["split"] == split_name]
        if frame.empty:
            continue
        small = [f"class {value}: {int(frame.iloc[0][f'severity_{value}'])}" for value in CLASS_VALUES if int(frame.iloc[0][f"severity_{value}"]) < MIN_CLASS_RECORDS]
        status = "warn" if small else "pass"
        checks.append(make_check(f"class_support_{split_name}", status, "; ".join(small) or "all classes supported", f"each class at least {MIN_CLASS_RECORDS}", "Minority-class metrics are unreliable below this support"))
    return checks


def check_class_source_dependence(class_by_split_source):
    checks = []
    for split_name in SPLIT_NAMES:
        frame = class_by_split_source[class_by_split_source["split"] == split_name]
        dependent = []
        for value in CLASS_VALUES:
            column = f"severity_{value}"
            total = frame[column].sum()
            if total == 0:
                continue
            top = frame.loc[frame[column].idxmax()]
            share = 100.0 * top[column] / total
            if share >= SINGLE_SOURCE_SHARE_PERCENT:
                dependent.append(f"class {value}: {share:.1f}% from {top['source']}")
        status = "warn" if dependent else "pass"
        checks.append(make_check(f"class_source_dependence_{split_name}", status, "; ".join(dependent) or "no class dominated by one source", f"below {SINGLE_SOURCE_SHARE_PERCENT:.0f}% from one source", "A class that comes from one source may be learned as a source signal"))
    return checks


def check_unseen_categories(unseen):
    if unseen.empty:
        return make_check("unseen_categories_in_test", "pass", "no data", "", "")
    test_rows = unseen[(unseen["split"] == "test") & (unseen["kind"] == policy.KIND_CATEGORICAL)]
    high = test_rows[test_rows["unseen_row_pct"] >= UNSEEN_ROW_WARN_PERCENT]
    observed = "; ".join(f"{row['feature']}: {row['unseen_row_pct']}%" for row in high.to_dict("records")) or "none"
    return make_check("unseen_categories_in_test", "warn" if len(high) else "pass", observed, f"below {UNSEEN_ROW_WARN_PERCENT:.0f}% of test rows", "Test rows whose category never appears in training")


def check_uncataloged(uncataloged_columns):
    status = "warn" if uncataloged_columns else "pass"
    return make_check("uncataloged_input_columns", status, ";".join(uncataloged_columns) or "none", "none", "New input columns are not used until the policy classifies them")


def run_checks(connection, input_path, dataset_columns, tables, train_end, validation_end, uncataloged_columns):
    bounds = split_bounds(connection)
    checks = [
        check_row_count(connection, input_path),
        check_target_values(connection),
        check_split_labels(connection),
        check_splits_not_empty(bounds),
        check_split_order(bounds),
        check_split_cutoffs(bounds, train_end, validation_end),
        check_unique_ids(connection),
        check_dataset_columns(dataset_columns),
        check_no_leakage(dataset_columns),
        check_train_classes(tables["split_summary"]),
    ]
    checks.extend(check_class_minimums(tables["split_summary"]))
    checks.extend(check_class_source_dependence(tables["class_by_split_source"]))
    checks.append(check_unseen_categories(tables["unseen_categories"]))
    checks.append(check_uncataloged(uncataloged_columns))
    return checks


def count_statuses(checks):
    counts = {"pass": 0, "info": 0, "warn": 0, "fail": 0}
    for check in checks:
        counts[check["status"]] += 1
    return counts
