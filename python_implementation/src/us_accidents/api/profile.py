import json

import duckdb

from us_accidents.api.errors import unavailable
from us_accidents.api.features import (
    CATEGORY_INPUTS,
    EXPECTED_TIME_KEYS,
    NUMERIC_INPUTS,
    TIME_GROUPS,
    supported_features,
)
from us_accidents.api.settings import ApiSettings
from us_accidents.training.contract import TrainingInputError, load_contract, require_file
from us_accidents.training.data import quote_name, quote_text, split_condition

NUMERIC_TOLERANCE = 1e-9


def load_run(settings: ApiSettings) -> dict:
    path = require_file(settings.model_directory / "selected_model.json", "Run python -m us_accidents.training first.")
    return json.loads(path.read_text(encoding="utf-8"))


def time_lookup(connection, source: str, key_expression: str, names: tuple) -> dict:
    columns = []
    for name in names:
        quoted = quote_name(name)
        columns.append(f"min({quoted}), max({quoted})")
    rows = connection.execute(
        f"SELECT {key_expression} AS lookup_key, {', '.join(columns)} FROM {source} GROUP BY lookup_key ORDER BY lookup_key"
    ).fetchall()
    lookup = {}
    for row in rows:
        values = {}
        for position, name in enumerate(names):
            low, high = row[1 + position * 2], row[2 + position * 2]
            consistent = abs(high - low) <= NUMERIC_TOLERANCE if isinstance(low, float) else low == high
            if not consistent:
                raise TrainingInputError(f"{name} is not determined by {key_expression}; the API cannot derive it safely.")
            values[name] = low
        lookup[str(row[0])] = values
    return lookup


def build_profile(settings: ApiSettings) -> dict:
    run = load_run(settings)
    unsupported = sorted(set(run["features"]) - supported_features())
    if unsupported:
        raise TrainingInputError(f"The selected model uses features the API does not collect: {', '.join(unsupported)}")
    require_file(settings.parquet_path, "Run python -m us_accidents.cli clean first.")
    contract = load_contract(settings.contract_directory)
    source = f"read_parquet({quote_text(settings.parquet_path.as_posix())})"
    connection = duckdb.connect()
    try:
        connection.execute(f"SET memory_limit = '{settings.memory_limit_gib}GB'")
        time_features = {}
        for group, (expression, names) in TIME_GROUPS.items():
            lookup = time_lookup(connection, source, expression, names)
            missing = [key for key in EXPECTED_TIME_KEYS[group] if str(key) not in lookup]
            if missing:
                raise TrainingInputError(f"The cleaned data has no rows for {group} values {missing}.")
            time_features[group] = lookup
        categories = {}
        training = split_condition("train", contract)
        for field, column in CATEGORY_INPUTS.items():
            quoted = quote_name(column)
            rows = connection.execute(
                f"SELECT DISTINCT {quoted} FROM {source} WHERE {training} AND {quoted} IS NOT NULL ORDER BY 1"
            ).fetchall()
            categories[field] = [row[0] for row in rows]
        ranges = {}
        for field, column in NUMERIC_INPUTS.items():
            quoted = quote_name(column)
            low, high = connection.execute(f"SELECT min({quoted}), max({quoted}) FROM {source}").fetchone()
            ranges[field] = {"minimum": low, "maximum": high}
    finally:
        connection.close()
    profile = {
        "model": run["selected_model"],
        "model_generated_utc": run["generated_utc"],
        "time_features": time_features,
        "categories": categories,
        "numeric_ranges": ranges,
    }
    settings.profile_path.parent.mkdir(parents=True, exist_ok=True)
    settings.profile_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    return profile


def load_profile(settings: ApiSettings, run: dict) -> dict:
    if not settings.profile_path.is_file():
        raise unavailable("The inference profile is missing. Run python -m us_accidents.api prepare.")
    profile = json.loads(settings.profile_path.read_text(encoding="utf-8"))
    current = (run["selected_model"], run["generated_utc"])
    if (profile["model"], profile["model_generated_utc"]) != current:
        raise unavailable("The inference profile is outdated. Run python -m us_accidents.api prepare.")
    return profile
