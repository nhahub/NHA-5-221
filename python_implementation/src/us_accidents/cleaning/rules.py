from us_accidents.data.schema import (
    DATASET_FIRST_DATE,
    DATASET_LAST_DATE_EXCLUSIVE,
    UNITED_STATES_LATITUDE_RANGE,
    UNITED_STATES_LONGITUDE_RANGE,
)

REQUIRED_RAW_COLUMNS = ("ID", "Severity", "Start_Time", "Start_Lat", "Start_Lng")

TRIM_ONLY_TEXT_COLUMNS = ("ID", "Source", "Description", "Street", "City", "County")
PLACEHOLDER_TEXT_COLUMNS = ("State", "Country", "Timezone", "Airport_Code", "Weather_Condition")
EXTRA_PLACEHOLDERS = {"Weather_Condition": ("n/a precipitation",)}
UPPERCASE_COLUMNS = ("State", "Country", "Airport_Code")
LIGHTING_COLUMNS = ("Sunrise_Sunset", "Civil_Twilight", "Nautical_Twilight", "Astronomical_Twilight")
ZIPCODE_COLUMN = "Zipcode"
WIND_DIRECTION_COLUMN = "Wind_Direction"
WEATHER_CONDITION_COLUMN = "Weather_Condition"
DESCRIPTION_COLUMN = "Description"

BOOLEAN_COLUMNS = (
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
)

TIMESTAMP_COLUMNS = ("Start_Time", "End_Time", "Weather_Timestamp")

WEATHER_NUMERIC_COLUMNS = (
    "Temperature(F)",
    "Wind_Chill(F)",
    "Humidity(%)",
    "Pressure(in)",
    "Visibility(mi)",
    "Wind_Speed(mph)",
    "Precipitation(in)",
)

HARD_BOUNDS = {
    "Distance(mi)": (0.0, None),
    "Temperature(F)": (-100.0, 140.0),
    "Wind_Chill(F)": (-100.0, 140.0),
    "Humidity(%)": (0.0, 100.0),
    "Pressure(in)": (20.0, 35.0),
    "Visibility(mi)": (0.0, 200.0),
    "Wind_Speed(mph)": (0.0, 250.0),
    "Precipitation(in)": (0.0, 50.0),
}

NUMERIC_COLUMNS = tuple(HARD_BOUNDS)

WINDOW_START = DATASET_FIRST_DATE
WINDOW_END_EXCLUSIVE = DATASET_LAST_DATE_EXCLUSIVE
US_LATITUDE_RANGE = UNITED_STATES_LATITUDE_RANGE
US_LONGITUDE_RANGE = UNITED_STATES_LONGITUDE_RANGE

REJECTION_ORDER = (
    "invalid_severity",
    "missing_id",
    "unparsable_start_time",
    "start_time_outside_dataset_window",
    "missing_start_coordinates",
    "invalid_start_coordinates",
    "start_coordinates_outside_united_states",
    "exact_duplicate_row",
)

COMPASS_POINTS = (
    "N",
    "NNE",
    "NE",
    "ENE",
    "E",
    "ESE",
    "SE",
    "SSE",
    "S",
    "SSW",
    "SW",
    "WSW",
    "W",
    "WNW",
    "NW",
    "NNW",
)

WIND_ALIASES = {
    "NORTH": "N",
    "SOUTH": "S",
    "EAST": "E",
    "WEST": "W",
    "VAR": "VAR",
    "VARIABLE": "VAR",
    "CALM": "CALM",
}

WIND_NORMALIZATION = {**{point: point for point in COMPASS_POINTS}, **WIND_ALIASES}

WIND_BUCKETS = {
    "N": "North",
    "NNE": "North",
    "NNW": "North",
    "NE": "Northeast",
    "E": "East",
    "ENE": "East",
    "ESE": "East",
    "SE": "Southeast",
    "S": "South",
    "SSE": "South",
    "SSW": "South",
    "SW": "Southwest",
    "W": "West",
    "WNW": "West",
    "WSW": "West",
    "NW": "Northwest",
    "VAR": "Variable",
    "CALM": "Calm",
}

UNAVAILABLE_BUCKET = "Unavailable"
OTHER_BUCKET = "Other"

WEATHER_BUCKET_RULES = (
    ("Thunderstorm", ("thunder", "t-storm")),
    ("Tornado", ("tornado", "funnel")),
    ("Ice and hail", ("hail", "ice pellet", "sleet", "freezing", "wintry")),
    ("Snow", ("snow",)),
    ("Rain", ("rain", "drizzle", "shower", "precipitation")),
    ("Fog and haze", ("fog", "mist", "haze", "smoke", "dust", "sand", "volcanic ash")),
    ("Windy", ("wind", "squall")),
    ("Cloudy", ("cloud", "overcast")),
    ("Clear", ("clear", "fair", "sunny")),
)

WEATHER_BUCKETS = tuple(bucket for bucket, _ in WEATHER_BUCKET_RULES) + (OTHER_BUCKET, UNAVAILABLE_BUCKET)

TIME_OF_DAY_BANDS = (
    ("Night", 0, 5),
    ("Morning", 6, 11),
    ("Afternoon", 12, 17),
    ("Evening", 18, 23),
)

MISSING_FLAG_COLUMNS = (
    "Temperature(F)",
    "Wind_Chill(F)",
    "Humidity(%)",
    "Pressure(in)",
    "Visibility(mi)",
    "Wind_Speed(mph)",
    "Precipitation(in)",
    "Weather_Condition",
    "Wind_Direction",
    "Sunrise_Sunset",
    "Weather_Timestamp",
)

ROW_GROUP_SIZE = 500000
OUTPUT_FILE_NAME = "us_accidents_clean.parquet"
SAMPLE_OUTPUT_FILE_NAME = "us_accidents_clean_sample.parquet"


def missing_flag_name(column: str) -> str:
    return column.split("(")[0] + "_Missing"
