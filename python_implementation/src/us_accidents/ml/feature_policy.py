from typing import NamedTuple

TARGET_SOURCE_COLUMN = "Severity"
TARGET_COLUMN = "target_Severity"
METADATA_PREFIX = "meta_"
ID_COLUMN = "meta_ID"
START_TIME_COLUMN = "meta_Start_Time"
YEAR_COLUMN = "meta_Year"
SOURCE_COLUMN = "meta_Source"
SAME_EVENT_COLUMN = "meta_Same_Event_Flag"
SPLIT_COLUMN = "meta_Split"

ROLE_TARGET = "target"
ROLE_METADATA = "metadata"
ROLE_FEATURE = "feature"
ROLE_DERIVED_SOURCE = "derived_source"
ROLE_EXCLUDED = "excluded"

KIND_NUMERIC = "numeric"
KIND_CATEGORICAL = "categorical"
KIND_BOOLEAN = "boolean"
KIND_HIGH_CARDINALITY = "high_cardinality"
KIND_NONE = "none"

CORE_GROUPS = ("time", "location", "weather", "road", "lighting")

FEATURE_SET_GROUPS = {
    "core": CORE_GROUPS,
    "core_plus_missingness": CORE_GROUPS + ("collection_process",),
    "core_plus_geo_keys": CORE_GROUPS + ("geo_key",),
    "full_candidate": CORE_GROUPS + ("collection_process", "geo_key"),
}

SOURCE_ABLATION_SET = "ablation_with_source"

FEATURE_SET_DESCRIPTIONS = {
    "core": "Report-time context: calendar, start location, weather, road annotations, lighting. Default model input.",
    "core_plus_missingness": "Core plus weather missing-value indicators and weather observation age. Tests collection-process signal.",
    "core_plus_geo_keys": "Core plus State and County and State and City keys. Needs training-only frequency encoding.",
    "full_candidate": "Union of all candidate features. Content of the ML dataset file, never a direct model input.",
    SOURCE_ABLATION_SET: "Core plus the data Source. Ablation experiment only, never a production input.",
}


class PolicyEntry(NamedTuple):
    column: str
    role: str
    kind: str
    group: str
    reason: str


def feature(column, kind, group, reason):
    return PolicyEntry(column, ROLE_FEATURE, kind, group, reason)


def excluded(column, group, reason):
    return PolicyEntry(column, ROLE_EXCLUDED, KIND_NONE, group, reason)


def metadata(column, group, reason):
    return PolicyEntry(column, ROLE_METADATA, KIND_NONE, group, reason)


ROAD_FEATURES = (
    "Amenity",
    "Bump",
    "Crossing",
    "Give_Way",
    "Junction",
    "No_Exit",
    "Railway",
    "Roundabout",
    "Station",
    "Stop",
    "Traffic_Calming",
    "Traffic_Signal",
)

NUMERIC_WEATHER = (
    "Temperature(F)",
    "Wind_Chill(F)",
    "Humidity(%)",
    "Pressure(in)",
    "Visibility(mi)",
    "Wind_Speed(mph)",
    "Precipitation(in)",
)

MISSINGNESS_FLAGS = (
    "Temperature_Missing",
    "Wind_Chill_Missing",
    "Humidity_Missing",
    "Pressure_Missing",
    "Visibility_Missing",
    "Wind_Speed_Missing",
    "Precipitation_Missing",
    "Weather_Timestamp_Missing",
)

MISSING_FLAG_ORDER = (
    "Temperature_Missing",
    "Wind_Chill_Missing",
    "Humidity_Missing",
    "Pressure_Missing",
    "Visibility_Missing",
    "Wind_Speed_Missing",
    "Precipitation_Missing",
    "Weather_Condition_Missing",
    "Wind_Direction_Missing",
    "Sunrise_Sunset_Missing",
    "Weather_Timestamp_Missing",
)


def build_catalog():
    entries = [
        metadata("ID", "identifier", "Record identifier. Used to prove splits do not overlap, never a feature."),
        metadata("Source", "collection_proxy", "Data provider. Strongly tied to the label scheme, see the source proxy screen. Ablation only."),
        PolicyEntry("Severity", ROLE_TARGET, KIND_NONE, "target", "Reported traffic impact on the original four-class scale. Not injury severity."),
        metadata("Start_Time", "split_key", "Chronological split key. Time of day and season enter through the cyclical features."),
        excluded("End_Time", "post_event", "Known only after the event ends."),
        excluded("Weather_Timestamp", "redundant", "Raw timestamp. Weather_Age_Min carries the usable part."),
        metadata("Year", "time_index", "Calendar year. Test years are unseen at training time and the label scheme shifts by year."),
        excluded("Month", "redundant", "Represented by Month_Sin and Month_Cos."),
        excluded("Month_Name", "redundant", "Label of Month."),
        excluded("Day", "redundant", "Day of month carries no stable signal."),
        excluded("Hour", "redundant", "Represented by Hour_Sin and Hour_Cos."),
        excluded("DayOfWeek", "redundant", "Represented by DayOfWeek_Sin and DayOfWeek_Cos."),
        excluded("Day_Name", "redundant", "Label of DayOfWeek."),
        feature("IsWeekend", KIND_BOOLEAN, "time", "Known from the start time."),
        excluded("Quarter", "redundant", "Coarser than Month_Sin and Month_Cos."),
        feature("Time_Of_Day", KIND_CATEGORICAL, "time", "Known from the start time."),
        feature("Hour_Sin", KIND_NUMERIC, "time", "Cyclical hour, known from the start time."),
        feature("Hour_Cos", KIND_NUMERIC, "time", "Cyclical hour, known from the start time."),
        feature("DayOfWeek_Sin", KIND_NUMERIC, "time", "Cyclical weekday, known from the start time."),
        feature("DayOfWeek_Cos", KIND_NUMERIC, "time", "Cyclical weekday, known from the start time."),
        feature("Month_Sin", KIND_NUMERIC, "time", "Cyclical month, known from the start time."),
        feature("Month_Cos", KIND_NUMERIC, "time", "Cyclical month, known from the start time."),
        feature("Start_Lat", KIND_NUMERIC, "location", "Reported start position."),
        feature("Start_Lng", KIND_NUMERIC, "location", "Reported start position."),
        excluded("End_Lat", "post_event", "End position is not proven to exist at report time and is missing for 100 percent of Source2 and Source3."),
        excluded("End_Lng", "post_event", "End position is not proven to exist at report time and is missing for 100 percent of Source2 and Source3."),
        excluded("Street", "high_cardinality", "Free text with very high cardinality and padding variants."),
        PolicyEntry("City", ROLE_DERIVED_SOURCE, KIND_NONE, "geo_key", "Used only inside the State_City key because city names repeat across states."),
        PolicyEntry("County", ROLE_DERIVED_SOURCE, KIND_NONE, "geo_key", "Used only inside the State_County key because county names repeat across states."),
        feature("State", KIND_CATEGORICAL, "location", "Known from the start position."),
        excluded("Zipcode", "high_cardinality", "Too granular for the baseline. Location is covered by coordinates and geo keys."),
        excluded("Country", "constant", "Single value."),
        feature("Timezone", KIND_CATEGORICAL, "location", "Known from the start position."),
        excluded("Airport_Code", "high_cardinality", "Weather station identifier and a location proxy."),
        excluded("Distance(mi)", "post_event", "Length of road affected is known only after the event and follows a source convention."),
        excluded("Duration_min", "post_event", "Known only after the event ends."),
    ]
    for name in NUMERIC_WEATHER:
        entries.append(feature(name, KIND_NUMERIC, "weather", "Nearest weather station reading at the report time."))
    entries.extend(
        [
            excluded("Wind_Direction", "redundant", "Raw compass codes. Wind_Dir_Bucket is the cleaned version."),
            feature("Wind_Dir_Bucket", KIND_CATEGORICAL, "weather", "Cleaned wind direction bucket with an explicit Unavailable value."),
            excluded("Weather_Condition", "high_cardinality", "Raw conditions. Weather_Bucket is the cleaned version."),
            feature("Weather_Bucket", KIND_CATEGORICAL, "weather", "Cleaned weather bucket with an explicit Unavailable value."),
            feature("Weather_Age_Min", KIND_NUMERIC, "collection_process", "Minutes between the weather reading and the start time. Reflects data collection, tested as an extension."),
        ]
    )
    for name in ROAD_FEATURES:
        entries.append(feature(name, KIND_BOOLEAN, "road", "Road annotation at the start position."))
    entries.extend(
        [
            excluded("Turning_Loop", "constant", "False in every record."),
            excluded("Road_Feature_Count", "redundant", "Sum of the road annotations."),
            excluded("Road_Feature_Unknown_Count", "constant", "Zero in every record."),
            feature("Sunrise_Sunset", KIND_CATEGORICAL, "lighting", "Lighting at the start time."),
            feature("Civil_Twilight", KIND_CATEGORICAL, "lighting", "Lighting at the start time."),
            excluded("Nautical_Twilight", "redundant", "Near duplicate of Civil_Twilight."),
            excluded("Astronomical_Twilight", "redundant", "Near duplicate of Civil_Twilight."),
        ]
    )
    for name in MISSING_FLAG_ORDER:
        if name in MISSINGNESS_FLAGS:
            entries.append(feature(name, KIND_BOOLEAN, "collection_process", "Missing-value indicator. Missingness changes by year, tested as an extension."))
        else:
            entries.append(excluded(name, "redundant", "Identical to an Unavailable or null value already present in a core feature."))
    entries.extend(
        [
            excluded("End_Coordinates_Missing", "post_event", "Describes the end position and separates Source1 from Source2 and Source3 exactly."),
            excluded("Flag_End_Before_Start", "post_event", "Derived from End_Time and zero in every record."),
            excluded("Flag_Duplicate_ID_Conflict", "constant", "Zero in every record."),
            metadata("Flag_Same_Event_Other_ID", "collection_process", "Computed from End_Time and event key. Used only to build a de-duplicated evaluation subset."),
        ]
    )
    return tuple(entries)


CATALOG = build_catalog()

DERIVED_ENTRIES = (
    PolicyEntry("State_County", ROLE_FEATURE, KIND_HIGH_CARDINALITY, "geo_key", "State and County joined, needs training-only frequency encoding."),
    PolicyEntry("State_City", ROLE_FEATURE, KIND_HIGH_CARDINALITY, "geo_key", "State and City joined, needs training-only frequency encoding."),
)


def all_entries():
    return CATALOG + DERIVED_ENTRIES


def catalog_columns():
    return [entry.column for entry in CATALOG]


def source_feature_columns():
    return [entry.column for entry in CATALOG if entry.role == ROLE_FEATURE]


def derived_source_columns():
    return [entry.column for entry in CATALOG if entry.role == ROLE_DERIVED_SOURCE]


def entries_for(feature_set):
    if feature_set == SOURCE_ABLATION_SET:
        core_entries = entries_for("core")
        source_entry = PolicyEntry(SOURCE_COLUMN, ROLE_METADATA, KIND_CATEGORICAL, "ablation", "Ablation only.")
        return core_entries + [source_entry]
    if feature_set not in FEATURE_SET_GROUPS:
        raise ValueError(f"Unknown feature set: {feature_set}")
    groups = FEATURE_SET_GROUPS[feature_set]
    return [entry for entry in all_entries() if entry.role == ROLE_FEATURE and entry.group in groups]


def feature_columns(feature_set):
    return [entry.column for entry in entries_for(feature_set)]


def columns_by_kind(feature_set):
    grouped = {}
    for entry in entries_for(feature_set):
        grouped.setdefault(entry.kind, []).append(entry.column)
    return grouped


def dataset_feature_columns():
    return feature_columns("full_candidate")


def dataset_columns():
    leading = [ID_COLUMN, START_TIME_COLUMN, YEAR_COLUMN, SOURCE_COLUMN, SAME_EVENT_COLUMN, SPLIT_COLUMN, TARGET_COLUMN]
    return leading + dataset_feature_columns()
