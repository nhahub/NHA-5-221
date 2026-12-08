EXPECTED_NUMERIC_COLUMNS = frozenset(
    {
        "Severity",
        "Start_Lat",
        "Start_Lng",
        "End_Lat",
        "End_Lng",
        "Distance(mi)",
        "Temperature(F)",
        "Wind_Chill(F)",
        "Humidity(%)",
        "Pressure(in)",
        "Visibility(mi)",
        "Wind_Speed(mph)",
        "Precipitation(in)",
        "Year",
        "Month",
        "Hour",
        "Day",
        "DayOfWeek",
        "Quarter",
        "Duration_min",
        "Road_Feature_Count",
    }
)

EXPECTED_BOOLEAN_COLUMNS = frozenset(
    {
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
        "Turning_Loop",
        "IsWeekend",
    }
)

EXPECTED_TIMESTAMP_COLUMNS = frozenset({"Start_Time", "End_Time", "Weather_Timestamp"})

CATEGORY_REPORT_COLUMNS = (
    "Source",
    "State",
    "Country",
    "Timezone",
    "Weather_Condition",
    "Wind_Direction",
    "Sunrise_Sunset",
    "Civil_Twilight",
    "Nautical_Twilight",
    "Astronomical_Twilight",
    "Severity_Label",
    "Weather_Bucket",
    "Wind_Dir_Bucket",
    "Time_Of_Day",
    "Year",
    "Month_Name",
    "Day_Name",
)

UNKNOWN_TEXT = "unknown"
OTHER_TEXT = "other"
SENTINEL_TEXTS = ("n/a", "na", "none", "nan", "null", "-", "--", "?", "undefined", "not available")

NUMERIC_TYPE_PREFIXES = (
    "TINYINT",
    "SMALLINT",
    "INTEGER",
    "BIGINT",
    "HUGEINT",
    "UTINYINT",
    "USMALLINT",
    "UINTEGER",
    "UBIGINT",
    "FLOAT",
    "DOUBLE",
    "DECIMAL",
)

SEVERITY_COLUMN = "Severity"
ID_COLUMN = "ID"
SOURCE_COLUMN = "Source"
START_TIME_COLUMN = "Start_Time"

EXPECTED_RAW_COLUMNS = (
    "ID",
    "Source",
    "Severity",
    "Start_Time",
    "End_Time",
    "Start_Lat",
    "Start_Lng",
    "End_Lat",
    "End_Lng",
    "Distance(mi)",
    "Description",
    "Street",
    "City",
    "County",
    "State",
    "Zipcode",
    "Country",
    "Timezone",
    "Airport_Code",
    "Weather_Timestamp",
    "Temperature(F)",
    "Wind_Chill(F)",
    "Humidity(%)",
    "Pressure(in)",
    "Visibility(mi)",
    "Wind_Direction",
    "Wind_Speed(mph)",
    "Precipitation(in)",
    "Weather_Condition",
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
    "Turning_Loop",
    "Sunrise_Sunset",
    "Civil_Twilight",
    "Nautical_Twilight",
    "Astronomical_Twilight",
)

NUMERIC_RULES = {
    "Distance(mi)": (0, 500),
    "Temperature(F)": (-100, 140),
    "Wind_Chill(F)": (-100, 140),
    "Humidity(%)": (0, 100),
    "Pressure(in)": (20, 35),
    "Visibility(mi)": (0, 100),
    "Wind_Speed(mph)": (0, 150),
    "Precipitation(in)": (0, 20),
}

CATEGORICAL_AUDIT_COLUMNS = (
    "Source",
    "Country",
    "Timezone",
    "State",
    "Weather_Condition",
    "Wind_Direction",
    "Sunrise_Sunset",
    "Civil_Twilight",
    "Nautical_Twilight",
    "Astronomical_Twilight",
)

HIGH_CARDINALITY_COLUMNS = ("City", "County", "Street", "Zipcode", "Airport_Code")

NORMALIZATION_COLUMNS = ("City", "County", "Street", "State", "Timezone", "Airport_Code", "Weather_Condition", "Wind_Direction")

FORMAT_PATTERN_COLUMNS = (
    "ID",
    "Zipcode",
    "Airport_Code",
    "State",
    "Country",
    "Start_Time",
    "End_Time",
    "Weather_Timestamp",
)

DUPLICATE_EVENT_KEY_COLUMNS = ("Start_Time", "Start_Lat", "Start_Lng", "End_Time", "Description")
TEXT_HYGIENE_EXCLUDED_COLUMNS = ("Description",)

END_TIME_COLUMN = "End_Time"
WEATHER_TIMESTAMP_COLUMN = "Weather_Timestamp"
STATE_COLUMN = "State"
DISTANCE_COLUMN = "Distance(mi)"

LATITUDE_RANGE = (-90.0, 90.0)
LONGITUDE_RANGE = (-180.0, 180.0)
UNITED_STATES_LATITUDE_RANGE = (17.0, 72.0)
UNITED_STATES_LONGITUDE_RANGE = (-180.0, -60.0)

DATASET_FIRST_DATE = "2016-01-01"
DATASET_LAST_DATE_EXCLUSIVE = "2024-01-01"

RARE_CATEGORY_RECORDS = 100
MAXIMUM_LISTED_CATEGORY_VALUES = 400
MISSING_WARNING_PERCENT = 5.0
ZERO_DISTANCE_WARNING_PERCENT = 10.0
LONG_DURATION_MINUTES = 10080
