from us_accidents.ml import feature_policy as policy

FORBIDDEN_NAME_FRAGMENTS = ("Severity", "End_", "Duration", "Distance")


def blocked_column_names():
    return {entry.column for entry in policy.CATALOG if entry.role != policy.ROLE_FEATURE}


def find_leaking_columns(columns, allow_source=False):
    blocked = blocked_column_names()
    leaking = set()
    for column in columns:
        if allow_source and column == policy.SOURCE_COLUMN:
            continue
        if column in blocked:
            leaking.add(column)
        elif column.startswith(policy.METADATA_PREFIX) or column == policy.TARGET_COLUMN:
            leaking.add(column)
        elif any(fragment in column for fragment in FORBIDDEN_NAME_FRAGMENTS):
            leaking.add(column)
    return sorted(leaking)


def require_no_leakage(columns, allow_source=False):
    leaking = find_leaking_columns(columns, allow_source=allow_source)
    if leaking:
        raise ValueError("Columns not allowed as model features: " + ", ".join(leaking))
